"""Campaign orchestrator tying parsing, agents, optimisation and explanations."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import zlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from threading import RLock
from time import perf_counter
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from app.agents import campaign_auditor, influencer_intel
from app.agents.trend_scout import (
    assess_go_live_timing,
    build_go_live_warning,
    forecast_window,
    get_topic_forecast,
    get_trend_report,
    match_creator_to_trend,
    trend_effect_applicable,
    trend_priority_multiplier,
)
from app.core.config import (
    APPROXIMATE_TARGET_LABEL,
    AS_OF_DATE,
    AS_OF_DATE_NOTE,
    PRICING_LABEL,
    TOTAL_RANGE_NOTE,
    campaign_db_path,
)
from app.core.formatting import examples_phrase, format_inr, format_views
from app.schemas.campaign import (
    AgentEffectOut,
    AgentEffectsOut,
    AgentReports,
    AssistantResponse,
    CampaignApproveResponse,
    CampaignOut,
    ConflictOut,
    CreatorPlanItem,
    CreatorSearchResponse,
    ExplanationsOut,
    GoLiveOut,
    MessageInterpretation,
    ParsedIntent,
    PlanConstraints,
    PlanRevision,
    RevisionSummary,
    TimingAssessmentOut,
    TrendOut,
)
from app.services import assistant, explanations, intent_parser, llm
from app.services.catalog import list_creators
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import (
    DummyPredictor,
    Predictor,
    TrainedPredictor,
    get_predictor,
)
from app.services.pricing import simulated_price_inr
from app.services.topics import catalog_topic_counts

MIN_TOPIC_CREATORS = 5
MAX_API_ALTERNATIVES = 20
MAX_EFFECT_EXAMPLES = 5

logger = logging.getLogger(__name__)


def conflict_spend_cap_inr(budget_inr: float) -> float:
    """Return the conflict hold cap: ₹0 until a human review override is confirmed.

    This supersedes the earlier 10%-of-budget cap, which did not block normal-priced
    creators and therefore made an override change nothing.
    """
    if budget_inr < 0:
        return 0.0
    return 0.0


DISAGREEMENT_RULE = (
    "Disagreement rule: if Trend Scout shows a rising topic (14-day forecast at least +5%) "
    "and Campaign Auditor flags the creator for unusual patterns or incomplete observations, "
    "hold the creator out of the plan with a ₹0 spend cap until the manager confirms a human "
    "review. Show both pieces of evidence and display 'Verify before paying'. This is a "
    "review flag, not an accusation. The manager may override the ₹0 hold only after "
    "explicitly confirming a human review; an override makes the creator eligible for "
    "selection, creates a new revision and keeps the original evidence visible."
)


def _bounded_ids(ids: list[str]) -> str:
    return examples_phrase(len(ids), ids[:MAX_EFFECT_EXAMPLES])


def _build_agent_effects(
    entries: list[dict[str, Any]],
    main_result: Any,
    parsed: ParsedIntent,
) -> list[AgentEffectOut]:
    """Counterfactual plans without each agent (isolated effect on selected plan)."""
    specs = [
        (
            "trend_scout",
            "Trend Scout",
            "Re-optimises without the bounded trend priority multiplier and without the "
            "rising-topic ₹0 conflict hold (the disagreement rule also depends on Trend "
            "Scout). Displayed model predictions are unchanged.",
        ),
        (
            "influencer_intel",
            "Influencer Intel",
            "Re-optimises using subscriber count as a naive reach proxy instead of model "
            "predictions; displayed predictions and all other inputs are unchanged.",
        ),
        (
            "campaign_auditor",
            "Campaign Auditor",
            "Re-optimises without the brand-fit priority boost, the 70% category/tag "
            "supported-spend rule, auditor review flags or the ₹0 conflict hold; the topic "
            "relevance filter still applies.",
        ),
    ]
    current_alloc: dict[str, float] = dict(main_result.allocations_inr)
    current_ids = set(main_result.selected_ids)
    effects: list[AgentEffectOut] = []
    for agent, label, assumption in specs:
        candidates: list[OptimizerCandidate] = []
        for entry in entries:
            creator_id = entry["creator_id"]
            price = entry["price"]
            brand_boost = entry["brand_boost"]
            preferred_boost = entry["preferred_boost"]
            trend_multiplier = entry["trend_multiplier"]
            base_kwargs = {
                "mandatory": entry["mandatory"],
                "excluded": entry["excluded"],
                "relevant": entry["relevant"],
                "supported_by_metadata": entry.get("supported_by_metadata", True),
            }
            if agent == "trend_scout":
                priority_weight = brand_boost * preferred_boost
                predicted_views = entry["predicted_views"]
                spend_cap = None
            elif agent == "campaign_auditor":
                priority_weight = preferred_boost * trend_multiplier
                predicted_views = entry["predicted_views"]
                spend_cap = None
                base_kwargs["supported_by_metadata"] = True
            else:
                priority_weight = entry["priority_weight"]
                predicted_views = max(float(entry["subscribers"]), 1.0)
                spend_cap = entry["effective_spend_cap"]
            candidates.append(
                OptimizerCandidate(
                    creator_id=creator_id,
                    price_inr=price,
                    predicted_views=predicted_views,
                    priority_weight=priority_weight,
                    spend_cap_inr=spend_cap,
                    **base_kwargs,
                )
            )
        try:
            cf_result = solve_campaign(
                candidates,
                parsed.budget_inr,
                max_budget_share_per_creator=parsed.max_budget_share_per_creator,
                minimum_creators=parsed.minimum_creators,
            )
        except ValueError as exc:
            effects.append(
                AgentEffectOut(
                    agent=agent,
                    label=label,
                    without_agent_assumption=assumption,
                    summary=(
                        f"Without {label}, no feasible plan could be solved under the current "
                        f"constraints: {exc}"
                    ),
                    feasible=False,
                    note="Counterfactual solver did not return an optimal plan.",
                )
            )
            continue
        cf_alloc: dict[str, float] = dict(cf_result.allocations_inr)
        cf_ids = set(cf_result.selected_ids)
        added = sorted(cf_ids - current_ids)
        dropped = sorted(current_ids - cf_ids)
        all_ids = current_ids | cf_ids | set(current_alloc) | set(cf_alloc)
        spend_shifted = (
            sum(abs(cf_alloc.get(cid, 0.0) - current_alloc.get(cid, 0.0)) for cid in all_ids) / 2.0
        )
        allocation_changes = []
        for cid in sorted(
            all_ids,
            key=lambda item: abs(cf_alloc.get(item, 0.0) - current_alloc.get(item, 0.0)),
            reverse=True,
        ):
            current_value = round(float(current_alloc.get(cid, 0.0)), 2)
            cf_value = round(float(cf_alloc.get(cid, 0.0)), 2)
            if abs(cf_value - current_value) >= 0.01:
                allocation_changes.append(
                    {
                        "creator_id": cid,
                        "with_agent_inr": current_value,
                        "without_agent_inr": cf_value,
                    }
                )
            if len(allocation_changes) >= MAX_EFFECT_EXAMPLES:
                break
        if not added and not dropped and spend_shifted < 0.01:
            summary = (
                f"Without {label}, the selected creators and SIMULATED spend would be unchanged."
            )
        else:
            parts = [f"Without {label}:"]
            if added:
                parts.append(f"would add {len(added)} creator(s); {_bounded_ids(added)}.")
            else:
                parts.append("would add no creators.")
            if dropped:
                parts.append(f"would drop {len(dropped)} creator(s); {_bounded_ids(dropped)}.")
            else:
                parts.append("would drop no creators.")
            parts.append(f"SIMULATED spend moved: {format_inr(spend_shifted)}.")
            summary = " ".join(parts)
        effects.append(
            AgentEffectOut(
                agent=agent,
                label=label,
                without_agent_assumption=assumption,
                summary=summary,
                creators_added_without_agent=added[:MAX_EFFECT_EXAMPLES],
                creators_dropped_without_agent=dropped[:MAX_EFFECT_EXAMPLES],
                added_count=len(added),
                dropped_count=len(dropped),
                spend_shifted_inr=round(spend_shifted, 2),
                allocation_changes=allocation_changes,
                feasible=True,
            )
        )
    return effects


def _plan_go_live_timing(
    items: list[CreatorPlanItem],
    campaign_topics: list[str],
    *,
    go_live: date,
    as_of: date,
    horizon_end: date,
) -> tuple[list[str], list[TimingAssessmentOut]]:
    trends: dict[str, TrendOut] = {}
    for item in items:
        if item.selected and item.trend.matched:
            trends.setdefault(item.trend.topic_key, item.trend)
    for topic in campaign_topics:
        forecast = get_topic_forecast(topic)
        if forecast:
            trends.setdefault(
                forecast["key"],
                TrendOut(
                    topic_key=forecast["key"],
                    topic_label=forecast["label"],
                    matched=True,
                    growth_pct_14d=forecast["growth_pct_14d"],
                    direction=forecast["direction"],
                    data_sufficient=bool(
                        forecast.get("data_sufficient", forecast["direction"] != "not_enough_data")
                    ),
                    median_daily_views=forecast.get("median_daily_views"),
                    attention_proxy_only=True,
                    forecast_note=forecast["forecast_note"],
                ),
            )
        elif topic not in trends:
            trends[topic] = TrendOut(
                topic_key=topic,
                topic_label=topic,
                matched=True,
                growth_pct_14d=0.0,
                direction="stable",
                attention_proxy_only=True,
                note="No forecast data available for this campaign topic.",
            )
    assessments = [
        assess_go_live_timing(trend, go_live_date=go_live, horizon_end=horizon_end)
        for trend in trends.values()
    ]
    warnings: list[str] = []
    if not assessments:
        if go_live > horizon_end:
            warnings.append(
                f"Go-live {go_live.isoformat()} is beyond the 14-day Trend Scout forecast "
                f"horizon ending {horizon_end.isoformat()}; topic attention beyond that date "
                "is not forecast."
            )
        if go_live < as_of:
            warnings.append(
                f"Go-live {go_live.isoformat()} is before the as-of date {as_of.isoformat()}; "
                "the trend forecast starts after the as-of date."
            )
    for assessment in assessments:
        if assessment.warning and assessment.warning not in warnings:
            warnings.append(assessment.warning)
    return warnings, assessments


def _resolve_go_live(
    parsed: ParsedIntent,
) -> tuple[date, str, str, date, date, str, str | None, str]:
    as_of_date = date.fromisoformat(AS_OF_DATE)
    horizon_start, horizon_end_text = forecast_window()
    horizon_end = date.fromisoformat(horizon_end_text)
    stated_go_live = parsed.brief.go_live_date
    go_live_date = stated_go_live or (as_of_date + timedelta(days=7))
    go_live_source = "manager" if stated_go_live else "assumed"
    go_live_issue = parsed.brief.go_live_date_issue
    if stated_go_live:
        go_live_note = f"Go-live date {go_live_date.isoformat()} was stated by the manager."
        if go_live_issue:
            go_live_note += (
                f" The latest requested date could not be read: {go_live_issue} "
                "The earlier manager-stated date was kept."
            )
    elif go_live_issue:
        go_live_note = (
            f"A go-live date was stated, but it could not be read: {go_live_issue} "
            f"Assuming {go_live_date.isoformat()} (7 days after the as-of date "
            f"{AS_OF_DATE}) as a fallback, not because no date was stated."
        )
    else:
        go_live_note = (
            f"No go-live date was stated; assuming {go_live_date.isoformat()} "
            f"(7 days after the as-of date {AS_OF_DATE})."
        )
    return (
        as_of_date,
        horizon_start,
        horizon_end_text,
        horizon_end,
        go_live_date,
        go_live_source,
        go_live_issue,
        go_live_note,
    )


def _score_candidates(
    parsed: ParsedIntent,
    creators: list[dict[str, Any]],
    predictions: list[Any],
    campaign_topics: list[str],
    go_live_date: date,
    horizon_end: date,
) -> tuple[list[dict[str, Any]], list[OptimizerCandidate]]:
    items_partial: list[dict[str, Any]] = []
    candidates: list[OptimizerCandidate] = []
    campaign_topic_set = set(campaign_topics)
    trend_cache: dict[tuple[str, str, tuple[str, ...]], Any] = {}
    go_live_warning_cache: dict[tuple[Any, ...], str | None] = {}
    for creator, prediction in zip(creators, predictions, strict=True):
        creator_id = creator["id"]
        history = influencer_intel.compare_with_history(creator, prediction)
        auditor = campaign_auditor.audit_creator(creator, parsed.priorities, campaign_topics)
        metadata_topics = campaign_auditor.metadata_support_topics(creator, campaign_topics)
        supported_by_metadata = not campaign_topics or bool(metadata_topics)
        rising_creator = influencer_intel.assess_rising_creator(creator)
        trend_key = (
            str(creator.get("primary_topic", "other")),
            str(creator.get("category_name", "")),
            tuple(str(tag) for tag in creator.get("tags", [])),
        )
        base_trend = trend_cache.get(trend_key)
        if base_trend is None:
            base_trend = match_creator_to_trend(creator)
            trend_cache[trend_key] = base_trend
        trend_multiplier = trend_priority_multiplier(base_trend)
        go_live_key = (
            base_trend.topic_key,
            base_trend.topic_label,
            base_trend.direction,
            base_trend.data_sufficient,
            base_trend.growth_pct_14d,
        )
        if go_live_key not in go_live_warning_cache:
            go_live_warning_cache[go_live_key] = build_go_live_warning(
                base_trend, go_live_date=go_live_date, horizon_end=horizon_end
            )
        go_live_warning = go_live_warning_cache[go_live_key]
        trend = base_trend.model_copy(
            update={
                "priority_weight_multiplier": trend_multiplier,
                "go_live_warning": go_live_warning,
            }
        )
        price = simulated_price_inr(creator["subscribers"])
        mandatory = creator_id in parsed.included_creators
        explicitly_excluded = creator_id in parsed.excluded_creators and not mandatory
        avoid_reason = intent_parser.avoid_match_reason(creator, parsed.brief.things_to_avoid)
        avoid_excluded = avoid_reason is not None and not mandatory
        excluded = explicitly_excluded or avoid_excluded
        primary_topic = str(creator.get("primary_topic", "other"))
        relevant = not campaign_topics or primary_topic in campaign_topic_set
        conflict_active = bool(
            (relevant or mandatory)
            and trend_effect_applicable(trend)
            and trend.direction == "rising"
            and auditor.review_required
        )
        base_spend_cap = None
        effective_spend_cap = None
        conflict = ConflictOut()
        override_applied = False
        if conflict_active:
            base_spend_cap = conflict_spend_cap_inr(parsed.budget_inr)
            override_applied = creator_id in parsed.conflict_overrides
            evidence = [
                f"Trend Scout: {trend.topic_label} {trend.growth_pct_14d:+.1f}% "
                f"({trend.direction}; Wikipedia attention proxy only).",
                f"Campaign Auditor: {' '.join(auditor.flags)}",
            ]
            cap_note = (
                "Conflict hold: spend cap ₹0, so the creator is held out of the plan until "
                "the manager confirms a human review."
            )
            if override_applied:
                effective_spend_cap = None
                override_note = (
                    "Manager confirmed an override of the ₹0 conflict hold after human "
                    "review; the creator is eligible again and the original evidence remains "
                    "visible."
                )
                message = (
                    f"Conflicting evidence remains on record: Trend Scout shows rising "
                    f"Wikipedia attention for '{trend.topic_label}' "
                    f"({trend.growth_pct_14d:+.1f}% 14-day forecast, attention proxy only), "
                    f"while Campaign Auditor flags an unusual pattern for {creator_id}: "
                    f"{' '.join(auditor.flags)} {override_note} Original guidance: "
                    "Verify before paying. This is a flag for human review, not an accusation."
                )
                conflict = ConflictOut(
                    active=True,
                    topic_label=trend.topic_label,
                    message=message,
                    rule=DISAGREEMENT_RULE,
                    spend_cap_inr=base_spend_cap,
                    effective_spend_cap_inr=None,
                    spend_cap_enforced=False,
                    verify_before_paying=True,
                    override_applied=True,
                    override_note=override_note,
                    evidence=evidence,
                )
            else:
                effective_spend_cap = base_spend_cap
                message = (
                    f"Conflicting evidence: Trend Scout shows rising Wikipedia attention "
                    f"for '{trend.topic_label}' ({trend.growth_pct_14d:+.1f}% 14-day "
                    f"forecast, attention proxy only), while Campaign Auditor flags an "
                    f"unusual pattern for {creator_id}: {' '.join(auditor.flags)} "
                    f"{cap_note} Verify before paying. This is a flag for human review, "
                    "not an accusation."
                )
                conflict = ConflictOut(
                    active=True,
                    topic_label=trend.topic_label,
                    message=message,
                    rule=DISAGREEMENT_RULE,
                    spend_cap_inr=base_spend_cap,
                    effective_spend_cap_inr=base_spend_cap,
                    spend_cap_enforced=True,
                    verify_before_paying=True,
                    override_applied=False,
                    override_note=None,
                    evidence=evidence,
                )
        preferred_categories = {str(category).lower() for category in parsed.preferred_categories}
        creator_category = str(creator.get("category_name", "")).lower()
        creator_tags = {str(tag).lower() for tag in creator.get("tags", [])}
        preferred_boost = (
            1.5
            if creator_category in preferred_categories
            or preferred_categories.intersection(creator_tags)
            else 1.0
        )
        brand_boost = 1.0 + 0.35 * auditor.brand_relevance
        priority_weight = brand_boost * preferred_boost * trend_multiplier
        candidates.append(
            OptimizerCandidate(
                creator_id=creator_id,
                price_inr=price,
                predicted_views=prediction.predicted_views,
                priority_weight=priority_weight,
                mandatory=mandatory,
                excluded=excluded,
                spend_cap_inr=effective_spend_cap,
                relevant=relevant,
                supported_by_metadata=supported_by_metadata,
            )
        )
        items_partial.append(
            {
                "creator": creator,
                "creator_id": creator_id,
                "prediction": prediction,
                "predicted_views": prediction.predicted_views,
                "subscribers": int(creator["subscribers"]),
                "history": history,
                "auditor": auditor,
                "rising_creator": rising_creator,
                "trend": trend,
                "conflict": conflict,
                "price": price,
                "priority_weight": priority_weight,
                "brand_boost": brand_boost,
                "preferred_boost": preferred_boost,
                "trend_multiplier": trend_multiplier,
                "effective_spend_cap": effective_spend_cap,
                "explicitly_excluded": explicitly_excluded,
                "avoid_excluded": avoid_excluded,
                "avoid_reason": avoid_reason,
                "mandatory": mandatory,
                "excluded": excluded,
                "relevant": relevant,
                "supported_by_metadata": supported_by_metadata,
                "metadata_topics": metadata_topics,
            }
        )
    return items_partial, candidates


def _selection_status(
    entry: dict[str, Any],
    *,
    parsed: ParsedIntent,
    selected: bool,
    blocked_set: set[str],
    max_share_blocked_set: set[str],
    max_share_cap: float,
    campaign_topics: list[str],
    supported_target_pct: int,
    supported_share_pct: float,
    supported_rule_met: bool,
) -> tuple[str, str]:
    creator = entry["creator"]
    creator_id = creator["id"]
    auditor = entry["auditor"]
    conflict = entry["conflict"]
    price = entry["price"]
    primary_topic = str(creator.get("primary_topic", "other"))
    if entry["explicitly_excluded"]:
        status = "excluded"
        status_reason = "Excluded by manager constraint."
    elif entry["avoid_excluded"]:
        status = "excluded"
        status_reason = f"Excluded by manager's avoid constraint: {entry['avoid_reason']}."
    elif not entry["relevant"] and not selected:
        status = "filtered_out_by_relevance"
        status_reason = (
            "Filtered out by relevance before optimisation: primary topic "
            f"'{primary_topic}' is not in campaign topic(s) "
            f"{', '.join(campaign_topics) or 'none'} "
            f"(brand fit {auditor.brand_relevance:.2f})."
        )
        if conflict.override_applied:
            status_reason += (
                " Manager override applied so the ₹0 conflict hold is lifted, but the "
                "creator is still not selected because it is outside the campaign "
                "topic filter."
            )
    elif creator_id in blocked_set:
        status = "blocked_by_conflict_cap"
        status_reason = (
            "Held out of the plan with a ₹0 conflict spend cap until the manager "
            "confirms a human review; verify before paying."
        )
    elif creator_id in max_share_blocked_set:
        status = "not_selected"
        status_reason = (
            f"Not selected: SIMULATED price {format_inr(price)} exceeds the max budget "
            f"share assumption of {parsed.max_budget_share_per_creator:.0%} "
            f"({format_inr(max_share_cap)})."
        )
        if conflict.override_applied:
            status_reason = (
                "Manager override applied, so the ₹0 conflict hold is lifted, but the "
                "creator is still not selected: " + status_reason
            )
    elif selected:
        status = "selected"
        topics_text = ", ".join(campaign_topics) or "none"
        metadata_gap = (
            f"category '{creator.get('category_name', 'Unknown')}' and tags do not "
            f"indicate campaign topic(s) {topics_text}"
        )
        if supported_rule_met:
            unsupported_selection_reason = (
                "Selected within the allowed unsupported-spend remainder: at least "
                f"{supported_target_pct}% of planned spend goes to creators whose "
                f"category or tags support the campaign topic(s); {metadata_gap}. "
                "Verify relevance before paying."
            )
        else:
            unsupported_selection_reason = (
                "Chosen only because the plan cannot reach the "
                f"{supported_target_pct}% supported-spend target without creators "
                "whose category or tags do not support the campaign topic(s) "
                f"(best attainable supported share {supported_share_pct:.1f}%); "
                f"{metadata_gap}. Verify relevance before paying."
            )
        if creator_id in parsed.included_creators:
            status_reason = "Mandatory inclusion by manager constraint."
            if not entry["relevant"]:
                status_reason += " Overrides the relevance filter."
            if not entry["supported_by_metadata"]:
                status_reason += (
                    f" {metadata_gap[0].upper() + metadata_gap[1:]}; selected because "
                    "the manager required this creator."
                )
        elif conflict.override_applied:
            status_reason = (
                "Selected after the manager confirmed a human review override of the "
                "₹0 conflict hold; original evidence remains visible."
            )
            if not entry["supported_by_metadata"]:
                status_reason += " " + unsupported_selection_reason
        elif not entry["supported_by_metadata"]:
            status_reason = unsupported_selection_reason
        else:
            status_reason = (
                "Selected by the budget optimiser for high priority-weighted "
                "predicted value within budget and editable assumptions."
            )
    else:
        status = "not_selected"
        if not entry["supported_by_metadata"]:
            status_reason = (
                "Not selected: category "
                f"'{creator.get('category_name', 'Unknown')}' and tags do not indicate "
                f"campaign topic(s) {', '.join(campaign_topics) or 'none'}; the plan "
                f"targets at least {supported_target_pct}% of planned spend on "
                "creators whose category or tags support the campaign topic(s), and "
                "this creator was not needed within that target or the fallback plan."
            )
            if conflict.override_applied:
                status_reason = (
                    "Manager override applied, so the ₹0 conflict hold is lifted, but "
                    + status_reason[0].lower()
                    + status_reason[1:]
                )
        else:
            status_reason = (
                "Not selected: lower priority-weighted predicted value per simulated "
                "rupee under the budget, relevance, max-share and minimum-creator "
                "constraints."
            )
            if conflict.override_applied:
                status_reason = (
                    "Manager override applied, so the ₹0 conflict hold is lifted and "
                    "the creator is eligible, but it is still not selected: lower "
                    "priority-weighted predicted value per simulated rupee under the "
                    "budget and current constraints."
                )
    return status, status_reason


def _build_plan_items(
    parsed: ParsedIntent,
    items_partial: list[dict[str, Any]],
    result: Any,
    campaign_topics: list[str],
    selected_set: set[str],
    blocked_set: set[str],
    max_share_blocked_set: set[str],
    max_share_cap: float,
    supported_target_pct: int,
    supported_share_pct: float,
    supported_rule_met: bool,
) -> list[CreatorPlanItem]:
    items: list[CreatorPlanItem] = []
    for entry in items_partial:
        creator = entry["creator"]
        creator_id = creator["id"]
        prediction = entry["prediction"]
        auditor = entry["auditor"]
        trend = entry["trend"]
        conflict = entry["conflict"]
        price = entry["price"]
        selected = creator_id in selected_set
        primary_topic = str(creator.get("primary_topic", "other"))
        status, status_reason = _selection_status(
            entry,
            parsed=parsed,
            selected=selected,
            blocked_set=blocked_set,
            max_share_blocked_set=max_share_blocked_set,
            max_share_cap=max_share_cap,
            campaign_topics=campaign_topics,
            supported_target_pct=supported_target_pct,
            supported_share_pct=supported_share_pct,
            supported_rule_met=supported_rule_met,
        )
        recommendation = explanations.build_recommendation(
            creator_id=creator_id,
            selected=selected,
            status_reason=status_reason,
            prediction=prediction,
            history=entry["history"],
            auditor=auditor,
            trend=trend,
            conflict=conflict,
            trend_multiplier=entry["trend_multiplier"],
        )
        items.append(
            CreatorPlanItem(
                creator_id=creator_id,
                category_id=int(creator["category_id"]),
                category_name=creator["category_name"],
                tags=list(creator.get("tags", [])),
                primary_topic=primary_topic,
                topic_confidence=float(creator.get("topic_confidence", 0.0) or 0.0),
                supported_by_metadata=entry["supported_by_metadata"],
                subscribers=int(creator["subscribers"]),
                selected=selected,
                allocation_inr=round(result.allocations_inr.get(creator_id, 0.0), 2),
                simulated_price_inr=round(price, 2),
                pricing_label=PRICING_LABEL,
                predicted_views=prediction.predicted_views,
                lower_views=prediction.lower_views,
                upper_views=prediction.upper_views,
                prediction=prediction,
                history=entry["history"],
                auditor=auditor,
                trend=trend,
                conflict=conflict,
                value_per_rupee=round(prediction.predicted_views / price if price > 0 else 0.0, 4),
                priority_weight=round(entry["priority_weight"], 4),
                trend_priority_multiplier=entry["trend_multiplier"],
                rising_creator=entry["rising_creator"],
                recommendation=recommendation,
                selection_status=status,
                status_reason=status_reason,
            )
        )
    return items


def _coverage_summary(
    creators: list[dict[str, Any]],
    items: list[CreatorPlanItem],
    result: Any,
    campaign_topics: list[str],
    topic_pool_counts: dict[str, int],
    parsed: ParsedIntent,
    solve_time_ms: float,
    supported_target_pct: int,
    supported_share_pct: float,
    supported_rule_met: bool,
) -> dict[str, Any]:
    pool_size = len(creators)
    filtered_out_by_relevance = len(result.filtered_by_relevance_ids)
    relevant_candidates = pool_size - filtered_out_by_relevance
    excluded_by_avoid = sum(
        1
        for item in items
        if item.selection_status == "excluded"
        and item.status_reason.startswith("Excluded by manager's avoid constraint")
    )
    topic_coverage = {topic: int(topic_pool_counts.get(topic, 0)) for topic in campaign_topics}
    shortage_warnings: list[str] = []
    for topic in campaign_topics:
        count = topic_coverage.get(topic, 0)
        if count == 0:
            shortage_warnings.append(
                f"No creators in the pool are classified under topic '{topic}'; "
                "the plan cannot cover this topic from current data."
            )
        elif count < MIN_TOPIC_CREATORS:
            shortage_warnings.append(
                f"Limited data: only {count} creator(s) in the pool are classified under "
                f"topic '{topic}' (fewer than {MIN_TOPIC_CREATORS}); the plan may "
                "under-represent this topic."
            )
    if relevant_candidates == 0:
        shortage_warnings.append(
            "No creators match the campaign topic(s) "
            f"{', '.join(campaign_topics) or 'none'} after relevance filtering."
        )
    if result.effective_minimum_creators < parsed.minimum_creators:
        shortage_warnings.append(
            f"Requested at least {parsed.minimum_creators} creators, but only "
            f"{result.effective_minimum_creators} eligible relevant creator(s) can fit "
            "under the current budget and max-share assumption."
        )
    if result.total_allocated_inr > 0 and not supported_rule_met:
        shortage_warnings.append(
            f"Category/tag-supported creators account for {supported_share_pct:.1f}% of "
            f"planned spend, below the {supported_target_pct}% target. The plan used the "
            "highest supported-spend share attainable under the current budget and "
            "constraints."
        )
    relevance_filter_applied = bool(campaign_topics)
    relevance_filter_note = (
        ""
        if relevance_filter_applied
        else "No campaign topic matched the request; no relevance filter was applied "
        "(every creator passes the relevance check)."
    )
    coverage_note = (
        f"Pool size {pool_size}; relevant {relevant_candidates}; filtered out by relevance "
        f"{filtered_out_by_relevance}; excluded by avoid rules {excluded_by_avoid}; "
        f"eligible for solver {result.available_candidate_count}; selected "
        f"{len(result.selected_ids)}; supported-spend share {supported_share_pct:.1f}% "
        f"(target {supported_target_pct}%); solve time {solve_time_ms:.1f} ms."
    )
    if relevance_filter_note:
        coverage_note += " " + relevance_filter_note
    if shortage_warnings:
        coverage_note += " " + " ".join(shortage_warnings)
    return {
        "pool_size": pool_size,
        "relevant_candidates": relevant_candidates,
        "filtered_out_by_relevance": filtered_out_by_relevance,
        "excluded_by_avoid": excluded_by_avoid,
        "topic_coverage": topic_coverage,
        "shortage_warnings": shortage_warnings,
        "relevance_filter_applied": relevance_filter_applied,
        "relevance_filter_note": relevance_filter_note,
        "coverage_note": coverage_note,
    }


class CampaignService:
    def __init__(
        self, predictor: Predictor | None = None, db_path: str | Path | None = None
    ) -> None:
        self.predictor = predictor or get_predictor()
        self._campaigns: dict[str, dict[str, Any]] = {}
        self._prediction_lock = RLock()
        self._prediction_cache: tuple[Any, list[Any]] | None = None
        self._agent_effects_lock = RLock()
        self._agent_effects_cache: dict[str, list[AgentEffectOut]] = {}
        self._db_path = str(db_path) if db_path is not None else campaign_db_path()
        self._db_lock = RLock()
        if self._db_path != ":memory:":
            Path(self._db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self._db_path, check_same_thread=False)
        with self._db_lock:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS campaigns ("
                "campaign_id TEXT PRIMARY KEY, "
                "payload BLOB NOT NULL, "
                "updated_at TEXT NOT NULL)"
            )
            self._db.commit()

    def _summary_from_revision(self, revision: PlanRevision | RevisionSummary) -> RevisionSummary:
        if isinstance(revision, RevisionSummary):
            return revision
        return RevisionSummary(
            revision_id=revision.revision_id,
            version=revision.version,
            created_at=revision.created_at,
            budget_inr=revision.budget_inr,
            allocated_inr=revision.allocated_inr,
            selected_creator_ids=revision.selected_creator_ids,
            predicted_total_views=revision.predicted_total_views,
            lower_total_views=revision.lower_total_views,
            upper_total_views=revision.upper_total_views,
            total_range_note=revision.total_range_note,
            approved=revision.approved,
            change_summary=revision.change_summary,
        )

    def _record_payload(self, record: dict[str, Any]) -> bytes:
        revisions = record["revisions"]
        assistant_response = record.get("assistant_response")

        def compact(value: Any) -> str:
            return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

        older_revisions = ",".join(
            self._summary_from_revision(revision).model_dump_json() for revision in revisions[:-1]
        )
        assistant_json = assistant_response.model_dump_json() if assistant_response else "null"
        parts = [
            '{"campaign_id":',
            compact(record["campaign_id"]),
            ',"parsed":',
            record["parsed"].model_dump_json(),
            ',"older_revisions":[',
            older_revisions,
            '],"current_revision":',
            revisions[-1].model_dump_json(),
            ',"approval_message":',
            compact(record.get("approval_message")),
            ',"assistant_response":',
            assistant_json,
            ',"follow_up_question":',
            compact(record.get("follow_up_question")),
            ',"last_creator_id":',
            compact(record.get("last_creator_id")),
            "}",
        ]
        return "".join(parts).encode("utf-8")

    def _save_record(self, record: dict[str, Any]) -> None:
        campaign_id = record["campaign_id"]
        try:
            encoded = zlib.compress(self._record_payload(record), 1)
            updated_at = datetime.now(UTC).isoformat()
            with self._db_lock:
                self._db.execute(
                    "INSERT INTO campaigns (campaign_id, payload, updated_at) "
                    "VALUES (?, ?, ?) "
                    "ON CONFLICT(campaign_id) DO UPDATE SET "
                    "payload = excluded.payload, updated_at = excluded.updated_at",
                    (campaign_id, encoded, updated_at),
                )
                self._db.commit()
        except Exception as exc:
            logger.warning("Could not persist campaign %s (%s)", campaign_id, type(exc).__name__)

    def _deserialize_record(self, raw: bytes) -> dict[str, Any]:
        payload = json.loads(zlib.decompress(raw).decode("utf-8"))
        revisions: list[PlanRevision | RevisionSummary] = [
            RevisionSummary.model_validate(item) for item in payload.get("older_revisions", [])
        ]
        revisions.append(PlanRevision.model_validate(payload["current_revision"]))
        assistant_response = payload.get("assistant_response")
        return {
            "campaign_id": payload["campaign_id"],
            "parsed": ParsedIntent.model_validate(payload["parsed"]),
            "revisions": revisions,
            "approval_message": payload.get("approval_message"),
            "assistant_response": (
                AssistantResponse.model_validate(assistant_response) if assistant_response else None
            ),
            "follow_up_question": payload.get("follow_up_question"),
            "last_creator_id": payload.get("last_creator_id"),
        }

    def _get_record(self, campaign_id: str) -> dict[str, Any] | None:
        record = self._campaigns.get(campaign_id)
        if record is not None:
            return record
        try:
            with self._db_lock:
                row = self._db.execute(
                    "SELECT payload FROM campaigns WHERE campaign_id = ?", (campaign_id,)
                ).fetchone()
        except Exception as exc:
            logger.warning("Could not read campaign storage (%s)", type(exc).__name__)
            return None
        if row is None:
            return None
        try:
            record = self._deserialize_record(row[0])
        except Exception as exc:
            logger.warning(
                "Could not decode saved campaign %s (%s)", campaign_id, type(exc).__name__
            )
            return None
        self._campaigns[campaign_id] = record
        return record

    def _validate_constraints(self, parsed: ParsedIntent) -> None:
        known = {c["id"] for c in list_creators()}
        unknown_excluded = [c for c in parsed.excluded_creators if c not in known]
        unknown_included = [c for c in parsed.included_creators if c not in known]
        if unknown_excluded or unknown_included:
            raise ValueError(
                "Unknown creator IDs in constraints: "
                + ", ".join(sorted(set(unknown_excluded + unknown_included)))
            )
        overlap = sorted(set(parsed.excluded_creators).intersection(parsed.included_creators))
        if overlap:
            raise ValueError(f"Creator cannot be both included and excluded: {', '.join(overlap)}")

    def _campaign_relevant(self, item: CreatorPlanItem, parsed: ParsedIntent) -> bool:
        """Whether a creator is relevant to the campaign's topic filter."""
        campaign_topics = {str(topic) for topic in parsed.campaign_topics if str(topic).strip()}
        if not campaign_topics:
            return True
        return item.primary_topic in campaign_topics or item.creator_id in parsed.included_creators

    def _build_agents_summary(
        self, items: list[CreatorPlanItem], parsed: ParsedIntent
    ) -> AgentReports:
        trend_report = get_trend_report()
        selected = [item for item in items if item.selected]
        relevant_items = [item for item in items if self._campaign_relevant(item, parsed)]
        flagged = [
            {
                "creator_id": item.creator_id,
                "review_required": item.auditor.review_required,
                "flags": item.auditor.flags,
                "conflict_active": item.conflict.active,
                "conflict_override_applied": item.conflict.override_applied,
            }
            for item in relevant_items
            if item.auditor.review_required
        ]
        conflicts = [
            {
                "creator_id": item.creator_id,
                "topic_label": item.conflict.topic_label,
                "message": item.conflict.message,
                "rule": item.conflict.rule or DISAGREEMENT_RULE,
                "spend_cap_inr": item.conflict.spend_cap_inr,
                "effective_spend_cap_inr": item.conflict.effective_spend_cap_inr,
                "spend_cap_enforced": item.conflict.spend_cap_enforced,
                "verify_before_paying": item.conflict.verify_before_paying,
                "override_applied": item.conflict.override_applied,
                "override_note": item.conflict.override_note,
                "evidence": item.conflict.evidence,
            }
            for item in relevant_items
            if item.conflict.active
        ]
        return AgentReports(
            trend_scout=trend_report,
            influencer_intel={
                "predictor_mode": self.predictor.mode,
                "prediction_label": self.predictor.prediction_label,
                "target_label": APPROXIMATE_TARGET_LABEL,
                "as_of_date": AS_OF_DATE,
                "selected_creators": len(selected),
                "selected_with_sufficient_history": sum(
                    1 for item in selected if item.history.sufficient_history
                ),
                "selected_with_insufficient_history": sum(
                    1 for item in selected if not item.history.sufficient_history
                ),
                "selected_rising_creators": sum(
                    1 for item in selected if item.rising_creator.flagged
                ),
                "rising_creator_rule": (
                    "Heuristic signal: >=3 earlier completed posts and historical average "
                    "approximate day-7 proxy >=0.05x follower count; review signal only."
                ),
                "feature_notes": [
                    "Features used: log subscribers, log duration, duration-missing, "
                    "category, title length/word count.",
                    "No target video view trajectory or future outcomes are used as "
                    "model features.",
                    "Ranges are 80% error margins calibrated on a held-out period.",
                    "Rising-creator marks are computed from completed earlier posts only; "
                    "they are not model predictions or accusations.",
                ],
            },
            campaign_auditor={
                "flagged_creators": flagged,
                "conflict_resolutions": conflicts,
                "disagreement_rule": DISAGREEMENT_RULE,
                "assessment_note": (
                    "Flags identify unusual patterns for human review only; "
                    "they are never fraud accusations."
                ),
            },
        )

    def _predictions_for(self, creators: list[dict[str, Any]]) -> list[Any]:
        compatible = type(self.predictor) in (TrainedPredictor, DummyPredictor)
        if not compatible:
            return influencer_intel.predict_creators(self.predictor, creators)
        fields = (
            "id",
            "subscribers",
            "category_id",
            "median_duration_seconds",
            "median_title_chars",
            "median_title_words",
            "history_count",
            "history_recent_avg_views_proxy",
            "history_avg_views_proxy",
        )
        key = (
            id(self.predictor),
            self.predictor.mode,
            self.predictor.prediction_label,
            getattr(self.predictor, "blend_weight", None),
            tuple(tuple(creator.get(field) for field in fields) for creator in creators),
        )
        cached = self._prediction_cache
        if cached is not None and cached[0] == key:
            return list(cached[1])
        with self._prediction_lock:
            cached = self._prediction_cache
            if cached is not None and cached[0] == key:
                return list(cached[1])
            predictions = influencer_intel.predict_creators(self.predictor, creators)
            self._prediction_cache = (key, predictions)
            return list(predictions)

    def warm_predictions(self) -> None:
        """Populate the reusable prediction cache without failing app startup."""
        try:
            self._predictions_for(list_creators())
        except Exception as exc:
            logger.warning("Prediction warm-up skipped (%s)", type(exc).__name__)

    def _agent_effect_inputs(self, revision: PlanRevision) -> tuple[list[dict[str, Any]], Any, Any]:
        constraints = revision.constraints
        campaign_topics = [
            str(topic) for topic in constraints.campaign_topics if str(topic).strip()
        ]
        campaign_topic_set = set(campaign_topics)
        preferred_categories = {
            str(category).lower() for category in constraints.preferred_categories
        }
        included = set(constraints.included_creators)
        catalog_order = {creator["id"]: index for index, creator in enumerate(list_creators())}
        ordered_items = sorted(
            enumerate(revision.items),
            key=lambda pair: (
                catalog_order.get(pair[1].creator_id, len(catalog_order) + pair[0]),
                pair[0],
            ),
        )
        entries: list[dict[str, Any]] = []
        allocations: dict[str, float] = {}
        for _, item in ordered_items:
            creator_category = str(item.category_name).lower()
            creator_tags = {str(tag).lower() for tag in item.tags}
            preferred_boost = (
                1.5
                if creator_category in preferred_categories
                or preferred_categories.intersection(creator_tags)
                else 1.0
            )
            brand_boost = 1.0 + 0.35 * item.auditor.brand_relevance
            trend_multiplier = item.trend.priority_weight_multiplier
            priority_weight = brand_boost * preferred_boost * trend_multiplier
            mandatory = item.creator_id in included
            entries.append(
                {
                    "creator_id": item.creator_id,
                    "price": float(item.simulated_price_inr),
                    "predicted_views": item.predicted_views,
                    "subscribers": item.subscribers,
                    "brand_boost": brand_boost,
                    "preferred_boost": preferred_boost,
                    "trend_multiplier": trend_multiplier,
                    "priority_weight": priority_weight,
                    "mandatory": mandatory,
                    "excluded": item.selection_status == "excluded",
                    "relevant": (not campaign_topics or item.primary_topic in campaign_topic_set),
                    "supported_by_metadata": item.supported_by_metadata,
                    "effective_spend_cap": item.conflict.effective_spend_cap_inr,
                }
            )
            if item.selected:
                allocations[item.creator_id] = float(item.allocation_inr)
        main_result = SimpleNamespace(
            selected_ids=list(revision.selected_creator_ids),
            allocations_inr=allocations,
        )
        parsed = SimpleNamespace(
            budget_inr=constraints.budget_inr,
            max_budget_share_per_creator=constraints.max_budget_share_per_creator,
            minimum_creators=constraints.minimum_creators,
        )
        return entries, main_result, parsed

    def _ensure_agent_effects(self, revision: PlanRevision) -> list[AgentEffectOut]:
        if revision.agent_effects:
            return revision.agent_effects
        with self._agent_effects_lock:
            if revision.agent_effects:
                return revision.agent_effects
            cached = self._agent_effects_cache.get(revision.revision_id)
            if cached is None:
                entries, main_result, parsed = self._agent_effect_inputs(revision)
                cached = _build_agent_effects(entries, main_result, parsed)
                self._agent_effects_cache[revision.revision_id] = cached
            revision.agent_effects = cached
            return cached

    def get_agent_effects(self, campaign_id: str) -> AgentEffectsOut:
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        current = record["revisions"][-1]
        effects = self._ensure_agent_effects(current)
        return AgentEffectsOut(revision_id=current.revision_id, agent_effects=effects)

    def _build_revision(
        self,
        parsed: ParsedIntent,
        previous_revision: PlanRevision | None,
        change_summary: str,
    ) -> PlanRevision:
        plan_started = perf_counter()
        creators = list_creators()
        predict_started = perf_counter()
        predictions = self._predictions_for(creators)
        predict_ms = (perf_counter() - predict_started) * 1000.0
        campaign_topics = [str(topic) for topic in parsed.campaign_topics if str(topic).strip()]
        topic_pool_counts = catalog_topic_counts(creators)
        (
            as_of_date,
            horizon_start,
            horizon_end_text,
            horizon_end,
            go_live_date,
            go_live_source,
            go_live_issue,
            go_live_note,
        ) = _resolve_go_live(parsed)
        score_started = perf_counter()
        items_partial, candidates = _score_candidates(
            parsed,
            creators,
            predictions,
            campaign_topics,
            go_live_date,
            horizon_end,
        )
        score_ms = (perf_counter() - score_started) * 1000.0
        solve_started = perf_counter()
        result = solve_campaign(
            candidates,
            parsed.budget_inr,
            max_budget_share_per_creator=parsed.max_budget_share_per_creator,
            minimum_creators=parsed.minimum_creators,
        )
        solve_time_ms = (perf_counter() - solve_started) * 1000.0
        selected_set = set(result.selected_ids)
        blocked_set = set(result.blocked_ids)
        max_share_blocked_set = set(result.blocked_by_max_share_ids)
        max_share_cap = parsed.budget_inr * parsed.max_budget_share_per_creator
        supported_target_pct = round(result.supported_spend_target * 100)
        supported_share_pct = round(result.supported_spend_share * 100, 1)
        supported_rule_met = result.supported_spend_rule_met
        explain_started = perf_counter()

        items = _build_plan_items(
            parsed,
            items_partial,
            result,
            campaign_topics,
            selected_set,
            blocked_set,
            max_share_blocked_set,
            max_share_cap,
            supported_target_pct,
            supported_share_pct,
            supported_rule_met,
        )
        items.sort(
            key=lambda item: (item.selected, item.allocation_inr, item.predicted_views),
            reverse=True,
        )
        selected_items = [item for item in items if item.selected]
        predicted_total = sum(item.predicted_views for item in selected_items)
        lower_total = sum(item.lower_views for item in selected_items)
        upper_total = sum(item.upper_views for item in selected_items)

        why_not = explanations.build_why_not(items, parsed.budget_inr, result.total_allocated_inr)
        given_up = explanations.build_given_up(
            items,
            parsed.budget_inr,
            result.total_allocated_inr,
            predicted_total,
            previous_revision,
        )
        prove_wrong = explanations.build_could_prove_wrong(items, self.predictor.mode, AS_OF_DATE)
        go_live_warnings, timing_assessments = _plan_go_live_timing(
            items,
            campaign_topics,
            go_live=go_live_date,
            as_of=as_of_date,
            horizon_end=horizon_end,
        )
        if go_live_issue:
            go_live_warnings = [go_live_issue, *go_live_warnings]

        coverage = _coverage_summary(
            creators,
            items,
            result,
            campaign_topics,
            topic_pool_counts,
            parsed,
            solve_time_ms,
            supported_target_pct,
            supported_share_pct,
            supported_rule_met,
        )
        pool_size = coverage["pool_size"]
        relevant_candidates = coverage["relevant_candidates"]
        filtered_out_by_relevance = coverage["filtered_out_by_relevance"]
        excluded_by_avoid = coverage["excluded_by_avoid"]
        topic_coverage = coverage["topic_coverage"]
        shortage_warnings = coverage["shortage_warnings"]
        relevance_filter_applied = coverage["relevance_filter_applied"]
        relevance_filter_note = coverage["relevance_filter_note"]
        coverage_note = coverage["coverage_note"]
        version = 1 if previous_revision is None else previous_revision.version + 1
        explain_ms = (perf_counter() - explain_started) * 1000.0
        plan_time_ms = (perf_counter() - plan_started) * 1000.0
        revision = PlanRevision(
            revision_id=f"rev-{uuid4().hex[:8]}",
            version=version,
            created_at=datetime.now(UTC),
            budget_inr=round(parsed.budget_inr, 2),
            allocated_inr=round(result.total_allocated_inr, 2),
            remaining_inr=round(result.remaining_inr, 2),
            predicted_total_views=round(predicted_total, 1),
            lower_total_views=round(lower_total, 1),
            upper_total_views=round(upper_total, 1),
            total_range_note=TOTAL_RANGE_NOTE,
            selected_creator_ids=result.selected_ids,
            items=items,
            constraints=PlanConstraints(
                budget_inr=parsed.budget_inr,
                platform=parsed.platform,
                priorities=list(parsed.priorities),
                campaign_topics=list(campaign_topics),
                excluded_creators=list(parsed.excluded_creators),
                included_creators=list(parsed.included_creators),
                things_to_avoid=list(parsed.brief.things_to_avoid),
                preferred_categories=list(parsed.preferred_categories),
                max_budget_share_per_creator=parsed.max_budget_share_per_creator,
                minimum_creators=parsed.minimum_creators,
            ),
            explanations=ExplanationsOut(
                why_not=why_not,
                what_was_given_up=given_up,
                what_could_prove_this_wrong=prove_wrong,
            ),
            objective_score=round(result.objective_score, 2),
            solver_status=result.solver_status,
            predictor_mode=self.predictor.mode,
            prediction_label=self.predictor.prediction_label,
            pricing_label=PRICING_LABEL,
            change_summary=change_summary,
            pool_size=pool_size,
            relevant_candidates=relevant_candidates,
            filtered_out_by_relevance=filtered_out_by_relevance,
            excluded_by_avoid=excluded_by_avoid,
            eligible_candidates=result.available_candidate_count,
            solve_time_ms=round(solve_time_ms, 2),
            plan_time_ms=round(plan_time_ms, 2),
            coverage_note=coverage_note,
            shortage_warnings=shortage_warnings,
            supported_spend_share=round(result.supported_spend_share, 4),
            supported_spend_target=result.supported_spend_target,
            supported_spend_rule_met=supported_rule_met,
            topic_coverage=topic_coverage,
            relevance_filter_applied=relevance_filter_applied,
            relevance_filter_note=relevance_filter_note,
            disagreement_rule=DISAGREEMENT_RULE,
            go_live=GoLiveOut(
                date=go_live_date.isoformat(),
                source=go_live_source,
                assumption_note=go_live_note,
                forecast_window_start=horizon_start,
                forecast_window_end=horizon_end_text,
                forecast_horizon_days=14,
                warnings=go_live_warnings,
                timing_assessments=timing_assessments,
            ),
        )
        logger.info(
            "campaign_timing action=plan predict_ms=%.2f score_ms=%.2f solve_ms=%.2f "
            "explain_ms=%.2f plan_ms=%.2f",
            predict_ms,
            score_ms,
            solve_time_ms,
            explain_ms,
            plan_time_ms,
        )
        return revision

    def _revision_summaries(
        self, revisions: list[PlanRevision | RevisionSummary]
    ) -> list[RevisionSummary]:
        return [self._summary_from_revision(rev) for rev in revisions]

    def _campaign_out(self, record: dict[str, Any], *, persist: bool = True) -> CampaignOut:
        current = record["revisions"][-1]
        all_items = current.items
        campaign = CampaignOut(
            campaign_id=record["campaign_id"],
            as_of_date=AS_OF_DATE,
            as_of_note=AS_OF_DATE_NOTE,
            status="approved" if current.approved else "draft",
            predictor_mode=self.predictor.mode,
            prediction_label=self.predictor.prediction_label,
            pricing_label=PRICING_LABEL,
            current_revision=current,
            revisions=self._revision_summaries(record["revisions"]),
            agents=self._build_agents_summary(all_items, record["parsed"]),
            parsed=record["parsed"],
            approval_message=record.get("approval_message"),
            assistant_response=record.get("assistant_response"),
            follow_up_question=record.get("follow_up_question"),
        )
        if persist:
            self._save_record(record)
        return campaign

    def compact_campaign_for_api(self, campaign: CampaignOut) -> CampaignOut:
        """Trim large creator lists while keeping full revisions in service memory."""
        revision = campaign.current_revision
        selected_ids = {item.creator_id for item in revision.items if item.selected}
        flagged_ids = {
            item.creator_id
            for item in revision.items
            if self._campaign_relevant(item, campaign.parsed)
            and (item.auditor.review_required or item.conflict.active)
        }
        top_alternatives = revision.explanations.why_not[:MAX_API_ALTERNATIVES]
        alternative_ids = {entry.creator_id for entry in top_alternatives}
        included_ids = selected_ids | flagged_ids | alternative_ids
        compact_revision = revision.model_copy(
            update={
                "items": [item for item in revision.items if item.creator_id in included_ids],
                "explanations": revision.explanations.model_copy(
                    update={"why_not": top_alternatives}
                ),
            }
        )
        compact_auditor = campaign.agents.campaign_auditor
        compact_campaign = campaign.model_copy(
            update={
                "current_revision": compact_revision,
                "agents": campaign.agents.model_copy(
                    update={
                        "campaign_auditor": {
                            **compact_auditor,
                            "flagged_creators": compact_auditor.get("flagged_creators", [])[:50],
                            "conflict_resolutions": compact_auditor.get("conflict_resolutions", [])[
                                :50
                            ],
                        }
                    }
                ),
            }
        )
        return compact_campaign

    def search_creators(
        self, campaign_id: str, query: str, limit: int = 30
    ) -> CreatorSearchResponse:
        """Search the non-selected remainder of the current revision on demand."""
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        current = record["revisions"][-1]
        alternatives = [item for item in current.items if not item.selected]
        cleaned = " ".join(query.strip().split())
        tokens = [token for token in cleaned.lower().split() if token]
        matches: list[CreatorPlanItem] = []
        if len(cleaned) >= 2:
            for item in alternatives:
                haystack = " ".join(
                    [
                        item.creator_id,
                        item.primary_topic,
                        item.category_name,
                        *item.tags,
                    ]
                ).lower()
                if all(token in haystack for token in tokens):
                    matches.append(item)
        matches.sort(
            key=lambda item: (
                item.creator_id.lower() != cleaned.lower(),
                -item.predicted_views,
            )
        )
        returned = matches[:limit]
        return CreatorSearchResponse(
            query=cleaned,
            total_alternatives=len(alternatives),
            total_matches=len(matches),
            returned=len(returned),
            items=returned,
        )

    def _follow_up_question(self, parsed: ParsedIntent) -> str | None:
        missing_budget = any("No budget found" in warning for warning in parsed.warnings)
        if missing_budget:
            return (
                "No budget was stated, so this first plan uses ₹10,00,000 (SIMULATED planning "
                "default). What budget should I use? A different budget changes the selected "
                "creators."
            )
        if not parsed.campaign_topics:
            return (
                "No campaign topic matched, so this first plan considers all creators. Which "
                "topic should the campaign focus on? For example: education, technology, "
                "finance or fitness."
            )
        return None

    def create_campaign(self, sentence: str) -> CampaignOut:
        started = perf_counter()
        parse_started = perf_counter()
        parsed = intent_parser.parse_initial_sentence(sentence)
        parse_ms = (perf_counter() - parse_started) * 1000.0
        self._validate_constraints(parsed)
        build_started = perf_counter()
        revision = self._build_revision(
            parsed,
            previous_revision=None,
            change_summary="Initial plan generated from natural-language request.",
        )
        build_ms = (perf_counter() - build_started) * 1000.0
        campaign_id = f"camp-{uuid4().hex[:10]}"
        record = {
            "campaign_id": campaign_id,
            "parsed": parsed,
            "revisions": [revision],
            "approval_message": None,
            "assistant_response": None,
            "follow_up_question": self._follow_up_question(parsed),
            "last_creator_id": None,
        }
        self._campaigns[campaign_id] = record
        persist_started = perf_counter()
        campaign = self._campaign_out(record)
        persist_ms = (perf_counter() - persist_started) * 1000.0
        logger.info(
            "campaign_timing action=create parse_ms=%.2f build_ms=%.2f "
            "solve_ms=%.2f plan_ms=%.2f persist_ms=%.2f total_ms=%.2f",
            parse_ms,
            build_ms,
            revision.solve_time_ms,
            revision.plan_time_ms,
            persist_ms,
            (perf_counter() - started) * 1000.0,
        )
        return campaign

    def get_campaign(self, campaign_id: str) -> CampaignOut:
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        return self._campaign_out(record, persist=False)

    def _compose_reply(
        self, question: str, context: dict[str, Any], fallback: str
    ) -> tuple[str, str]:
        generated = llm.llm_compose_answer(question, context)
        if generated and assistant.numbers_are_grounded(generated, context):
            return generated, "ai"
        return fallback, "fallback"

    def _answer_message(
        self,
        record: dict[str, Any],
        campaign_id: str,
        sentence: str,
        understanding_source: str = "fallback",
    ) -> CampaignOut:
        current = record["revisions"][-1]
        explicit = intent_parser.CREATOR_ID_RE.search(sentence)
        if explicit:
            record["last_creator_id"] = explicit.group(0).upper()
        context, fallback, target_id = assistant.build_question_answer(
            current,
            record["parsed"].brief,
            sentence,
            record.get("last_creator_id"),
        )
        if target_id and any(item.creator_id == target_id for item in current.items):
            record["last_creator_id"] = target_id
        message, source = self._compose_reply(sentence, context, fallback)
        focus = context.get("focus_creator")
        if (
            source == "ai"
            and isinstance(focus, dict)
            and re.search(r"\bwhy\b.*\b(?:creator|choose|chosen|pick|picked)\b", sentence, re.I)
        ):
            creator_id = str(focus.get("creator_id", ""))
            needed_numbers = {
                format_views(float(focus.get(key, 0)))
                for key in ("predicted_views", "allocation_inr", "lower_views", "upper_views")
            }
            if creator_id not in message or not any(token in message for token in needed_numbers):
                message, source = fallback, "fallback"
        record["assistant_response"] = AssistantResponse(
            route="answer_question",
            message=message,
            source=source,
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            fallback_notice=llm.fallback_notice(),
        )
        return self._campaign_out(record)

    def _simple_answer(
        self,
        record: dict[str, Any],
        sentence: str,
        message: str,
        *,
        follow_up: str | None = None,
        route: str = "answer_question",
        understanding_source: str = "fallback",
        understood: str = "",
    ) -> CampaignOut:
        record["assistant_response"] = AssistantResponse(
            route=route,
            message=message,
            source="fallback",
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            understood=understood,
            fallback_notice=llm.fallback_notice(),
        )
        record["follow_up_question"] = follow_up
        return self._campaign_out(record)

    def _approval_message(
        self,
        record: dict[str, Any],
        sentence: str,
        *,
        not_ready: bool = False,
        understanding_source: str = "fallback",
    ) -> CampaignOut:
        """Explain approval without ever approving; only the Approve button approves."""
        current = record["revisions"][-1]
        _, fallback = assistant.build_approval_context(
            current,
            approved=current.approved,
            message=record.get("approval_message") if current.approved else None,
        )
        if current.approved:
            message = record.get("approval_message") or fallback
            if not_ready:
                message = (
                    "This revision is already approved. Approval can only happen through the "
                    "Approve plan button. " + message
                )
        elif not_ready:
            message = "Understood - I have not approved this plan; it remains a draft. " + fallback
        else:
            message = fallback
        record["assistant_response"] = AssistantResponse(
            route="ask_to_approve",
            message=message,
            source="fallback",
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            approved=current.approved,
            fallback_notice=llm.fallback_notice(),
        )
        record["follow_up_question"] = None
        return self._campaign_out(record)

    def _ask_for_budget(
        self,
        record: dict[str, Any],
        sentence: str,
        understanding_source: str = "fallback",
    ) -> CampaignOut:
        current = record["revisions"][-1]
        message = (
            f"What new budget should I use? The saved plan v{current.version} still uses "
            f"{format_inr(current.budget_inr)}; tell me the new amount in rupees, lakh or crore "
            "and I will re-optimise it."
        )
        return self._simple_answer(
            record,
            sentence,
            message,
            follow_up=message,
            understanding_source=understanding_source,
        )

    def _hypothetical_budget(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation,
        interpretation_source: str = "fallback",
    ) -> CampaignOut:
        current = record["revisions"][-1]
        budget = interpretation.budget_inr
        if budget is None and interpretation.budget_delta_inr is not None:
            budget = float(current.budget_inr) + float(interpretation.budget_delta_inr)
        if budget is None or budget <= 0:
            return self._simple_answer(
                record,
                sentence,
                "Tell me the hypothetical budget amount and I will compare it with the saved plan "
                "without changing it.",
                understanding_source=interpretation_source,
            )
        hypothetical_parsed = record["parsed"].model_copy(deep=True)
        hypothetical_parsed.budget_inr = float(budget)
        hypothetical_parsed.brief.budget_inr = float(budget)
        hypothetical_revision = self._build_revision(
            hypothetical_parsed,
            previous_revision=current,
            change_summary=f"Hypothetical budget {format_inr(budget)} (not saved).",
        )
        context, fallback = assistant.build_hypothetical_context(
            current, hypothetical_revision, float(budget)
        )
        message, source = self._compose_reply(sentence, context, fallback)
        record["assistant_response"] = AssistantResponse(
            route="answer_question",
            message=message,
            source=source,
            understanding_source="ai" if interpretation_source == "ai" else "fallback",
            question=sentence,
            fallback_notice=llm.fallback_notice(),
        )
        record["follow_up_question"] = None
        return self._campaign_out(record)

    def _what_if_go_live(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation_source: str = "fallback",
    ) -> CampaignOut:
        current = record["revisions"][-1]
        go_live_date, go_live_issue = intent_parser.extract_go_live_date_details(sentence)
        if go_live_date is None:
            reason = go_live_issue or (
                "Tell me the hypothetical go-live date (for example 5 January or next week) "
                "and I will compare it with the saved plan without changing it."
            )
            return self._simple_answer(
                record,
                sentence,
                f"{reason} The saved plan v{current.version} is unchanged.",
                understanding_source=interpretation_source,
            )
        horizon_start, horizon_end_text = forecast_window()
        horizon_end = date.fromisoformat(horizon_end_text)
        as_of = date.fromisoformat(AS_OF_DATE)
        warnings, assessments = _plan_go_live_timing(
            current.items,
            record["parsed"].campaign_topics,
            go_live=go_live_date,
            as_of=as_of,
            horizon_end=horizon_end,
        )
        context, fallback = assistant.build_go_live_what_if_context(
            current,
            hypothetical_date=go_live_date.isoformat(),
            hypothetical_source="manager",
            hypothetical_warnings=warnings,
            hypothetical_assessments=[
                assessment.model_dump(mode="json") for assessment in assessments
            ],
            current_assessments=[
                assessment.model_dump(mode="json")
                for assessment in current.go_live.timing_assessments
            ],
        )
        message, source = self._compose_reply(sentence, context, fallback)
        record["assistant_response"] = AssistantResponse(
            route="answer_question",
            message=message,
            source=source,
            understanding_source="ai" if interpretation_source == "ai" else "fallback",
            question=sentence,
            fallback_notice=llm.fallback_notice(),
        )
        record["follow_up_question"] = None
        return self._campaign_out(record)

    def _limitation_message(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation,
        interpretation_source: str = "fallback",
    ) -> CampaignOut:
        current = record["revisions"][-1]
        note = next(
            (item for item in interpretation.notes if "trust" in item.lower()),
            "Trust cannot be measured by this app; no trust metric or trust score exists.",
        )
        message = (
            f"I cannot measure trust. {note} The model predicts an approximate day-7 views proxy "
            "from public features, and Campaign Auditor flags are review signals only. I have not "
            f"changed the saved plan; revision v{current.version} still uses "
            f"{format_inr(current.budget_inr)}. You can ask about measurable signals such as "
            "predicted reach or brand relevance."
        )
        return self._simple_answer(
            record, sentence, message, understanding_source=interpretation_source
        )

    def _allow_categories(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation,
        interpretation_source: str,
    ) -> CampaignOut:
        terms, _ = intent_parser.normalize_avoid_terms(interpretation.avoid_remove)
        current_terms = record["parsed"].brief.things_to_avoid
        matched = [
            term
            for term in terms
            if any(term.lower() == current.lower() for current in current_terms)
        ]
        if not matched:
            label = ", ".join(terms) if terms else "that creator category"
            return self._simple_answer(
                record,
                sentence,
                f"{label} creators are not currently excluded by the saved plan, so there is "
                "nothing to undo and the plan is unchanged.",
                understanding_source=interpretation_source,
            )
        allow_only = MessageInterpretation(
            action="allow_categories",
            avoid_remove=list(interpretation.avoid_remove),
        )
        return self._change_plan(
            record,
            sentence,
            allow_only,
            "ai" if interpretation_source == "ai" else "fallback",
        )

    def _add_categories(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation,
        interpretation_source: str,
    ) -> CampaignOut:
        source = "ai" if interpretation_source == "ai" else "fallback"
        try:
            candidate_parsed, changes = intent_parser.apply_refinement(
                record["parsed"], sentence, interpretation, source
            )
            self._validate_constraints(candidate_parsed)
        except ValueError:
            requested = ", ".join(interpretation.creator_categories_add) or "that category"
            return self._simple_answer(
                record,
                sentence,
                f"I could not map '{requested}' to a creator category in the catalog, so I cannot "
                "add matching creators and the saved plan is unchanged.",
                understanding_source=interpretation_source,
            )
        previous = record["revisions"][-1]
        candidate_revision = self._build_revision(
            candidate_parsed,
            previous_revision=previous,
            change_summary=" ".join(changes),
        )
        selection_changed = (
            set(candidate_revision.selected_creator_ids) != set(previous.selected_creator_ids)
            or abs(candidate_revision.allocated_inr - previous.allocated_inr) > 0.01
        )
        if not selection_changed:
            requested = ", ".join(interpretation.creator_categories_add) or "requested"
            return self._simple_answer(
                record,
                sentence,
                f"I could not add more {requested} creators: every matching creator is already "
                "selected, or the remaining budget cannot fit another one. I have not changed the "
                f"saved plan (revision v{previous.version}).",
                understanding_source=interpretation_source,
            )
        return self._commit_revision(
            record,
            sentence,
            candidate_parsed,
            candidate_revision,
            changes,
            interpretation_source,
        )

    def _commit_revision(
        self,
        record: dict[str, Any],
        sentence: str,
        parsed: ParsedIntent,
        revision: PlanRevision,
        changes: list[str],
        understanding_source: str = "fallback",
        *,
        skip_llm_reply: bool = False,
        notice: str = "",
    ) -> CampaignOut:
        commit_started = perf_counter()
        previous = record["revisions"][-1]
        previously_avoided = {
            item.creator_id
            for item in previous.items
            if item.selection_status == "excluded"
            and item.status_reason.startswith("Excluded by manager's avoid constraint")
        }
        avoided_ids = [
            item.creator_id
            for item in revision.items
            if item.selection_status == "excluded"
            and item.status_reason.startswith("Excluded by manager's avoid constraint")
            and item.creator_id not in previously_avoided
        ]
        record["parsed"] = parsed
        record["revisions"].append(revision)
        record["approval_message"] = None
        record["follow_up_question"] = None
        context, fallback = assistant.build_change_context(
            previous, revision, parsed.brief, changes, avoided_ids
        )
        generated = None if skip_llm_reply else llm.llm_compose_answer(sentence, context)
        response_source = "fallback"
        message = fallback
        if generated and assistant.numbers_are_grounded(generated, context):
            if not avoided_ids or str(len(avoided_ids)) in generated:
                message = generated
                response_source = "ai"
        if re.search(r"\b(?:approve|approval|confirm|finali[sz]e|sign\s*off)\b", sentence, re.I):
            if "cannot approve" in message.lower():
                summary = (
                    f"Revision v{revision.version} uses a {format_inr(revision.budget_inr)} budget "
                    f"with {format_inr(revision.allocated_inr)} "
                    f"{revision.pricing_label} allocation across "
                    f"{len(revision.selected_creator_ids)} selected creators and "
                    f"{format_views(revision.predicted_total_views)} predicted views."
                )
            else:
                summary = (
                    f"Revision v{revision.version} uses a {format_inr(revision.budget_inr)} budget "
                    f"with {format_inr(revision.allocated_inr)} "
                    f"{revision.pricing_label} allocation across "
                    f"{len(revision.selected_creator_ids)} selected creators and "
                    f"{format_views(revision.predicted_total_views)} predicted views. "
                    "I have not approved this plan; chat messages cannot approve a plan. Click "
                    "the Approve plan button to approve it."
                )
            message = f"{message} {summary}"
        if notice:
            message = f"{message} {notice}"
        record["assistant_response"] = AssistantResponse(
            route="change_plan",
            message=message,
            source=response_source,
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            changed=changes,
            fallback_notice=llm.fallback_notice(),
        )
        persist_started = perf_counter()
        campaign = self._campaign_out(record)
        persist_ms = (perf_counter() - persist_started) * 1000.0
        commit_ms = (perf_counter() - commit_started) * 1000.0
        logger.info(
            "campaign_timing action=change stage=commit reply_ms=%.2f persist_ms=%.2f "
            "commit_ms=%.2f",
            commit_ms - persist_ms,
            persist_ms,
            commit_ms,
        )
        return campaign

    def _no_change_message(
        self,
        record: dict[str, Any],
        interpretation: MessageInterpretation | None,
        error: ValueError,
    ) -> str:
        current = record["revisions"][-1]
        if interpretation is not None and interpretation.action == "exclude_categories":
            terms, _ = intent_parser.normalize_avoid_terms(interpretation.avoid_add)
            if terms:
                label = ", ".join(terms)
                return (
                    f"No plan change: {label} creators are already excluded by the saved "
                    "plan, so there are none left to reduce or remove. "
                    f"Revision v{current.version} is unchanged."
                )
        if interpretation is not None and interpretation.action == "change_priorities":
            return (
                "No plan change: the saved plan already reflects those priorities. "
                f"Revision v{current.version} is unchanged."
            )
        return (
            "No plan change: that request does not change the budget, priorities, creators "
            f"or topics in the saved plan. Revision v{current.version} is unchanged."
        )

    def _change_plan(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation | None = None,
        interpretation_source: str | None = None,
        *,
        skip_llm_reply: bool = False,
        notice: str = "",
    ) -> CampaignOut:
        source = "ai" if interpretation_source == "ai" else "fallback"
        apply_started = perf_counter()
        try:
            parsed, changes = intent_parser.apply_refinement(
                record["parsed"], sentence, interpretation, source if interpretation else None
            )
            self._validate_constraints(parsed)
        except ValueError as exc:
            if "Could not find" not in str(exc):
                raise
            message = self._no_change_message(record, interpretation, exc)
            if notice:
                message = f"{message} {notice}"
            return self._simple_answer(
                record,
                sentence,
                message,
                understanding_source=interpretation_source or "fallback",
            )
        logger.info(
            "campaign_timing action=change stage=apply apply_ms=%.2f",
            (perf_counter() - apply_started) * 1000.0,
        )
        previous = record["revisions"][-1]
        revision = self._build_revision(
            parsed,
            previous_revision=previous,
            change_summary=" ".join(changes),
        )
        return self._commit_revision(
            record,
            sentence,
            parsed,
            revision,
            changes,
            interpretation_source or "fallback",
            skip_llm_reply=skip_llm_reply,
            notice=notice,
        )

    def refine_campaign(self, campaign_id: str, sentence: str) -> CampaignOut:
        started = perf_counter()
        result = self._refine_campaign(campaign_id, sentence)
        revision = result.current_revision
        logger.info(
            "campaign_timing action=change version=%s plan_ms=%.2f solve_ms=%.2f total_ms=%.2f",
            revision.version,
            revision.plan_time_ms,
            revision.solve_time_ms,
            (perf_counter() - started) * 1000.0,
        )
        return result

    def _refine_campaign(self, campaign_id: str, sentence: str) -> CampaignOut:
        interpret_started = perf_counter()
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        cleaned = " ".join(sentence.strip().split())
        exact_creator_command = intent_parser.is_exact_creator_command(cleaned)
        if exact_creator_command:
            interpretation = intent_parser.deterministic_interpret_message(cleaned)
            interpretation_source = "fallback"
        else:
            interpretation, interpretation_source = intent_parser.interpret_message(
                cleaned, record["parsed"].brief
            )
        action = interpretation.action
        if (
            action in ("ask_question", "change_priorities")
            and not record["parsed"].campaign_topics
            and record.get("follow_up_question")
        ):
            labels = intent_parser.fixed_topic_labels_for_term(cleaned)
            text_topics = intent_parser.topics_from_text(cleaned)
            if labels or text_topics:
                interpretation = MessageInterpretation(action="update_brief", topics=[cleaned])
                interpretation_source = "fallback"
                action = interpretation.action
        logger.info(
            "campaign_timing action=change stage=interpret interpret_ms=%.2f",
            (perf_counter() - interpret_started) * 1000.0,
        )
        if action in ("approval_mention", "not_ready_to_approve"):
            return self._approval_message(
                record,
                cleaned,
                not_ready=(action == "not_ready_to_approve"),
                understanding_source=interpretation_source,
            )
        if action == "ask_for_budget":
            return self._ask_for_budget(record, cleaned, interpretation_source)
        if action == "hypothetical_budget":
            return self._hypothetical_budget(record, cleaned, interpretation, interpretation_source)
        if action == "what_if_go_live":
            return self._what_if_go_live(record, cleaned, interpretation_source)
        if action == "explain_limitation":
            return self._limitation_message(record, cleaned, interpretation, interpretation_source)
        if action == "allow_categories":
            return self._allow_categories(record, cleaned, interpretation, interpretation_source)
        if action == "add_categories":
            return self._add_categories(record, cleaned, interpretation, interpretation_source)
        if action in {
            "change_budget",
            "exclude_categories",
            "change_priorities",
            "update_brief",
        }:
            _, sentence_includes, _ = intent_parser.extract_creator_directives(cleaned)
            requested_includes = {
                cid.upper() for cid in [*interpretation.include_creator_ids, *sentence_includes]
            }
            current = record["revisions"][-1]
            held = [
                item
                for item in current.items
                if item.creator_id in requested_includes
                and item.conflict.active
                and not item.conflict.override_applied
            ]
            if held:
                held_item = held[0]
                held_ids = {item.creator_id for item in held}
                other_interpretation = interpretation.model_copy(
                    update={
                        "include_creator_ids": [
                            cid
                            for cid in interpretation.include_creator_ids
                            if cid.upper() not in held_ids
                        ]
                    }
                )
                if intent_parser._has_change_fields(other_interpretation):
                    held_text = ", ".join(item.creator_id for item in held)
                    notice = (
                        f"Note: {held_text} is held out of the plan with a ₹0 conflict "
                        f"spend cap: Trend Scout shows rising attention for "
                        f"'{held_item.trend.topic_label}' while Campaign Auditor flags an "
                        "unusual pattern. Verify before paying. Confirm a human review "
                        "override first to make the creator eligible."
                    )
                    return self._change_plan(
                        record,
                        cleaned,
                        other_interpretation,
                        interpretation_source,
                        skip_llm_reply=exact_creator_command,
                        notice=notice,
                    )
                return self._simple_answer(
                    record,
                    cleaned,
                    (
                        f"{held_item.creator_id} is held out of the plan with a ₹0 conflict "
                        f"spend cap: Trend Scout shows rising attention for "
                        f"'{held_item.trend.topic_label}' while Campaign Auditor flags an "
                        "unusual pattern. Verify before paying. Confirm a human review "
                        "override first to make the creator eligible; I have not changed "
                        f"the saved plan (revision v{current.version})."
                    ),
                    understanding_source=interpretation_source,
                    understood=(
                        f"You asked to include {held_item.creator_id}. No plan changes "
                        "were applied because this creator is on a payment hold."
                    ),
                )
            return self._change_plan(
                record,
                cleaned,
                interpretation,
                interpretation_source,
                skip_llm_reply=exact_creator_command,
            )
        return self._answer_message(
            record, campaign_id, cleaned, understanding_source=interpretation_source
        )

    def override_conflict(self, campaign_id: str, creator_id: str, confirm: bool) -> CampaignOut:
        """Override a ₹0 conflict hold only after explicit manager confirmation."""
        if not confirm:
            raise ValueError(
                "Explicit confirmation is required before overriding the ₹0 conflict hold."
            )
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        current = record["revisions"][-1]
        creator_key = str(creator_id).strip().upper()
        item = next((entry for entry in current.items if entry.creator_id == creator_key), None)
        if item is None:
            raise ValueError(f"Unknown creator ID in the current revision: {creator_key}")
        if not item.conflict.active:
            raise ValueError(f"{creator_key} has no active conflict hold to override.")
        if item.conflict.override_applied:
            raise ValueError(f"{creator_key} conflict hold is already overridden.")
        parsed = record["parsed"].model_copy(deep=True)
        if creator_key not in parsed.conflict_overrides:
            parsed.conflict_overrides.append(creator_key)
        revision = self._build_revision(
            parsed,
            previous_revision=current,
            change_summary=(
                f"Manager confirmed a human review override of the ₹0 conflict hold for "
                f"{creator_key}."
            ),
        )
        overridden = next(
            (entry for entry in revision.items if entry.creator_id == creator_key), None
        )
        if overridden is None or not overridden.conflict.override_applied:
            raise ValueError(f"Could not apply a conflict hold override for {creator_key}.")
        sentence = f"Override ₹0 conflict hold for {creator_key} after completing human review."
        changes = [
            f"Manager confirmed a human review override of the ₹0 conflict hold for "
            f"{creator_key}; the creator is eligible and original conflicting evidence "
            "remains visible."
        ]
        return self._commit_revision(record, sentence, parsed, revision, changes, "fallback")

    def approve_campaign(self, campaign_id: str) -> CampaignApproveResponse:
        record = self._get_record(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        current = record["revisions"][-1]
        current.approved = True
        current.approved_at = datetime.now(UTC)
        record["approval_message"] = (
            f"Approved revision v{current.version} "
            f"({len(current.selected_creator_ids)} creators, "
            f"{format_inr(current.allocated_inr)} simulated spend)."
        )
        self._save_record(record)
        return CampaignApproveResponse(
            campaign_id=campaign_id,
            approved_revision_id=current.revision_id,
            message=record["approval_message"],
            revisions=self._revision_summaries(record["revisions"]),
        )

    def reset(self) -> None:
        self._campaigns.clear()
        self._agent_effects_cache.clear()
        with self._db_lock:
            self._db.execute("DELETE FROM campaigns")
            self._db.commit()
