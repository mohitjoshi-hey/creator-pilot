"""Campaign orchestrator tying parsing, agents, optimisation and explanations."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from time import perf_counter
from typing import Any
from uuid import uuid4

from app.core.config import (
    APPROXIMATE_TARGET_LABEL,
    AS_OF_DATE,
    AS_OF_DATE_NOTE,
    PRICING_LABEL,
)
from app.schemas.campaign import (
    AgentReports,
    AssistantResponse,
    CampaignApproveResponse,
    CampaignOut,
    ConflictOut,
    CreatorPlanItem,
    CreatorSearchResponse,
    ExplanationsOut,
    MessageInterpretation,
    ParsedIntent,
    PlanConstraints,
    PlanRevision,
    RevisionSummary,
)
from app.services import (
    assistant,
    campaign_auditor,
    explanations,
    influencer_intel,
    intent_parser,
    llm,
)
from app.services.catalog import list_creators
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import Predictor, get_predictor
from app.services.pricing import simulated_price_inr
from app.services.topics import catalog_topic_counts
from app.services.trend_scout import get_trend_report, match_creator_to_trend

MIN_TOPIC_CREATORS = 5
MAX_API_ALTERNATIVES = 20


class CampaignService:
    def __init__(self, predictor: Predictor | None = None) -> None:
        self.predictor = predictor or get_predictor()
        self._campaigns: dict[str, dict[str, Any]] = {}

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

    def _build_agents_summary(
        self, items: list[CreatorPlanItem], parsed: ParsedIntent
    ) -> AgentReports:
        trend_report = get_trend_report()
        selected = [item for item in items if item.selected]
        flagged = [
            {
                "creator_id": item.creator_id,
                "review_required": item.auditor.review_required,
                "flags": item.auditor.flags,
                "conflict_active": item.conflict.active,
            }
            for item in items
            if item.auditor.review_required
        ]
        conflicts = [
            {
                "creator_id": item.creator_id,
                "topic_label": item.conflict.topic_label,
                "message": item.conflict.message,
                "spend_cap_inr": item.conflict.spend_cap_inr,
                "verify_before_paying": item.conflict.verify_before_paying,
            }
            for item in items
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
                "feature_notes": [
                    "Features used: log subscribers, log duration, duration-missing, "
                    "category, title length/word count.",
                    "No target video view trajectory or future outcomes are used as "
                    "model features.",
                    "Intervals are 80% split-conformal intervals calibrated on the "
                    "calibration period.",
                ],
            },
            campaign_auditor={
                "flagged_creators": flagged,
                "conflict_resolutions": conflicts,
                "assessment_note": (
                    "Flags identify unusual patterns for human review only; "
                    "they are never fraud accusations."
                ),
            },
        )

    def _build_revision(
        self,
        parsed: ParsedIntent,
        previous_revision: PlanRevision | None,
        change_summary: str,
    ) -> PlanRevision:
        plan_started = perf_counter()
        creators = list_creators()
        predictions = influencer_intel.predict_creators(self.predictor, creators)
        campaign_topics = [str(topic) for topic in parsed.campaign_topics if str(topic).strip()]
        campaign_topic_set = set(campaign_topics)
        topic_pool_counts = catalog_topic_counts(creators)
        items_partial: list[dict[str, Any]] = []
        candidates: list[OptimizerCandidate] = []

        for creator, prediction in zip(creators, predictions, strict=True):
            creator_id = creator["id"]
            history = influencer_intel.compare_with_history(creator, prediction)
            auditor = campaign_auditor.audit_creator(creator, parsed.priorities, campaign_topics)
            trend = match_creator_to_trend(creator)
            price = simulated_price_inr(creator["subscribers"])
            conflict_active = bool(
                trend.matched and trend.direction == "rising" and auditor.review_required
            )
            spend_cap = None
            conflict = ConflictOut()
            if conflict_active:
                spend_cap = round(parsed.budget_inr * 0.10 / 1000.0) * 1000.0
                cap_note = f"Recommended spend for this creator is capped at ₹{spend_cap:,.0f}."
                if price > spend_cap:
                    cap_note += " Its simulated price exceeds the cap so it is blocked."
                conflict = ConflictOut(
                    active=True,
                    topic_label=trend.topic_label,
                    message=(
                        f"Conflicting evidence: Trend Scout shows rising Wikipedia attention "
                        f"for '{trend.topic_label}' ({trend.growth_pct_14d:+.1f}% 14-day "
                        f"forecast, attention proxy only), while Campaign Auditor flags an "
                        f"unusual pattern for {creator_id}: {' '.join(auditor.flags)} "
                        f"{cap_note} Verify before paying. This is a flag for human review, "
                        "not an accusation."
                    ),
                    spend_cap_inr=spend_cap,
                    verify_before_paying=True,
                    evidence=[
                        f"Trend Scout: {trend.topic_label} {trend.growth_pct_14d:+.1f}% "
                        "(Wikipedia attention proxy).",
                        f"Campaign Auditor: {' '.join(auditor.flags)}",
                    ],
                )
            preferred_categories = {
                str(category).lower() for category in parsed.preferred_categories
            }
            creator_category = str(creator.get("category_name", "")).lower()
            creator_tags = {str(tag).lower() for tag in creator.get("tags", [])}
            preferred_boost = (
                1.5
                if creator_category in preferred_categories
                or preferred_categories.intersection(creator_tags)
                else 1.0
            )
            priority_weight = (1.0 + 0.35 * auditor.brand_relevance) * preferred_boost
            mandatory = creator_id in parsed.included_creators
            explicitly_excluded = creator_id in parsed.excluded_creators
            avoid_reason = intent_parser.avoid_match_reason(creator, parsed.brief.things_to_avoid)
            avoid_excluded = avoid_reason is not None
            excluded = explicitly_excluded or avoid_excluded
            primary_topic = str(creator.get("primary_topic", "other"))
            relevant = not campaign_topics or primary_topic in campaign_topic_set
            candidates.append(
                OptimizerCandidate(
                    creator_id=creator_id,
                    price_inr=price,
                    predicted_views=prediction.predicted_views,
                    priority_weight=priority_weight,
                    mandatory=mandatory,
                    excluded=excluded,
                    spend_cap_inr=spend_cap,
                    relevant=relevant,
                )
            )
            items_partial.append(
                {
                    "creator": creator,
                    "prediction": prediction,
                    "history": history,
                    "auditor": auditor,
                    "trend": trend,
                    "conflict": conflict,
                    "price": price,
                    "priority_weight": priority_weight,
                    "explicitly_excluded": explicitly_excluded,
                    "avoid_excluded": avoid_excluded,
                    "avoid_reason": avoid_reason,
                    "relevant": relevant,
                }
            )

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

        items: list[CreatorPlanItem] = []
        for entry in items_partial:
            creator = entry["creator"]
            creator_id = creator["id"]
            prediction = entry["prediction"]
            auditor = entry["auditor"]
            conflict = entry["conflict"]
            price = entry["price"]
            selected = creator_id in selected_set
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
            elif creator_id in blocked_set:
                status = "blocked_by_conflict_cap"
                status_reason = (
                    "Blocked because its simulated price exceeds the auditor conflict spend cap; "
                    "verify before paying."
                )
            elif creator_id in max_share_blocked_set:
                status = "not_selected"
                status_reason = (
                    f"Not selected: SIMULATED price ₹{price:,.0f} exceeds the max budget share "
                    f"assumption of {parsed.max_budget_share_per_creator:.0%} "
                    f"(₹{max_share_cap:,.0f})."
                )
            elif selected:
                status = "selected"
                if creator_id in parsed.included_creators:
                    status_reason = "Mandatory inclusion by manager constraint."
                    if not entry["relevant"]:
                        status_reason += " Overrides the relevance filter."
                else:
                    status_reason = (
                        "Selected by PuLP optimisation for high priority-weighted "
                        "predicted value within budget and editable assumptions."
                    )
            else:
                status = "not_selected"
                status_reason = (
                    "Not selected: lower priority-weighted predicted value per simulated rupee "
                    "under the budget, relevance, max-share and minimum-creator constraints."
                )
            items.append(
                CreatorPlanItem(
                    creator_id=creator_id,
                    category_id=int(creator["category_id"]),
                    category_name=creator["category_name"],
                    tags=list(creator.get("tags", [])),
                    primary_topic=primary_topic,
                    topic_confidence=float(creator.get("topic_confidence", 0.0) or 0.0),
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
                    trend=entry["trend"],
                    conflict=conflict,
                    value_per_rupee=round(
                        prediction.predicted_views / price if price > 0 else 0.0, 4
                    ),
                    priority_weight=round(entry["priority_weight"], 4),
                    selection_status=status,
                    status_reason=status_reason,
                )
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
        relevance_filter_applied = bool(campaign_topics)
        relevance_filter_note = (
            ""
            if relevance_filter_applied
            else "No campaign topic matched the request; no relevance filter was applied "
            "(all creators eligible)."
        )
        coverage_note = (
            f"Pool size {pool_size}; relevant {relevant_candidates}; filtered out by relevance "
            f"{filtered_out_by_relevance}; excluded by avoid rules {excluded_by_avoid}; "
            f"eligible for solver {result.available_candidate_count}; selected "
            f"{len(result.selected_ids)}; solve time {solve_time_ms:.1f} ms."
        )
        if relevance_filter_note:
            coverage_note += " " + relevance_filter_note
        if shortage_warnings:
            coverage_note += " " + " ".join(shortage_warnings)

        version = 1 if previous_revision is None else previous_revision.version + 1
        plan_time_ms = (perf_counter() - plan_started) * 1000.0
        return PlanRevision(
            revision_id=f"rev-{uuid4().hex[:8]}",
            version=version,
            created_at=datetime.now(UTC),
            budget_inr=round(parsed.budget_inr, 2),
            allocated_inr=round(result.total_allocated_inr, 2),
            remaining_inr=round(result.remaining_inr, 2),
            predicted_total_views=round(predicted_total, 1),
            lower_total_views=round(lower_total, 1),
            upper_total_views=round(upper_total, 1),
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
            topic_coverage=topic_coverage,
            relevance_filter_applied=relevance_filter_applied,
            relevance_filter_note=relevance_filter_note,
        )

    def _revision_summaries(self, revisions: list[PlanRevision]) -> list[RevisionSummary]:
        return [
            RevisionSummary(
                revision_id=rev.revision_id,
                version=rev.version,
                created_at=rev.created_at,
                budget_inr=rev.budget_inr,
                allocated_inr=rev.allocated_inr,
                selected_creator_ids=rev.selected_creator_ids,
                predicted_total_views=rev.predicted_total_views,
                approved=rev.approved,
                change_summary=rev.change_summary,
            )
            for rev in revisions
        ]

    def _campaign_out(self, record: dict[str, Any]) -> CampaignOut:
        current = record["revisions"][-1]
        all_items = current.items
        return CampaignOut(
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

    def compact_campaign_for_api(self, campaign: CampaignOut) -> CampaignOut:
        """Trim large creator lists while keeping full revisions in service memory."""
        revision = campaign.current_revision.model_copy(deep=True)
        selected_ids = {item.creator_id for item in revision.items if item.selected}
        flagged_ids = {
            item.creator_id
            for item in revision.items
            if item.auditor.review_required or item.conflict.active
        }
        top_alternatives = revision.explanations.why_not[:MAX_API_ALTERNATIVES]
        alternative_ids = {entry.creator_id for entry in top_alternatives}
        included_ids = selected_ids | flagged_ids | alternative_ids
        revision.items = [item for item in revision.items if item.creator_id in included_ids]
        revision.explanations.why_not = top_alternatives
        compact_auditor = campaign.agents.campaign_auditor
        compact_campaign = campaign.model_copy(
            update={
                "current_revision": revision,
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
        record = self._campaigns.get(campaign_id)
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
        if not missing_budget:
            return None
        return (
            "No budget was stated, so this first plan uses ₹10,00,000 (SIMULATED planning "
            "default). What budget should I use? A different budget changes the selected "
            "creators."
        )

    def create_campaign(self, sentence: str) -> CampaignOut:
        parsed = intent_parser.parse_initial_sentence(sentence)
        self._validate_constraints(parsed)
        revision = self._build_revision(
            parsed,
            previous_revision=None,
            change_summary="Initial plan generated from natural-language request.",
        )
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
        return self._campaign_out(record)

    def get_campaign(self, campaign_id: str) -> CampaignOut:
        record = self._campaigns.get(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        return self._campaign_out(record)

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
        record["assistant_response"] = AssistantResponse(
            route="answer_question",
            message=message,
            source=source,
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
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
    ) -> CampaignOut:
        record["assistant_response"] = AssistantResponse(
            route=route,
            message=message,
            source="fallback",
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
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
            message = (
                "Understood - I have not approved this plan; it remains a draft. Chat messages "
                "cannot approve a plan; only the Approve plan button can approve it. " + fallback
            )
        else:
            message = fallback
        record["assistant_response"] = AssistantResponse(
            route="ask_to_approve",
            message=message,
            source="fallback",
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            approved=current.approved,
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
            f"₹{current.budget_inr:,.0f}; tell me the new amount in rupees, lakh or crore "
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
            change_summary=f"Hypothetical budget ₹{budget:,.0f} (not saved).",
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
            f"₹{current.budget_inr:,.0f}. You can ask about measurable signals such as predicted "
            "reach or brand relevance."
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
    ) -> CampaignOut:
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
        generated = llm.llm_compose_answer(sentence, context)
        response_source = "fallback"
        message = fallback
        if generated and assistant.numbers_are_grounded(generated, context):
            if not avoided_ids or str(len(avoided_ids)) in generated:
                message = generated
                response_source = "ai"
        if re.search(r"\b(?:approve|approval|confirm|finali[sz]e|sign\s*off)\b", sentence, re.I):
            summary = (
                f"Revision v{revision.version} uses a ₹{revision.budget_inr:,.0f} budget with "
                f"₹{revision.allocated_inr:,.0f} {revision.pricing_label} allocation across "
                f"{len(revision.selected_creator_ids)} selected creators and "
                f"{revision.predicted_total_views:,.0f} predicted views. "
                "I have not approved this plan; chat messages cannot approve a plan. Click the "
                "Approve plan button to approve it."
            )
            message = f"{message} {summary}"
        record["assistant_response"] = AssistantResponse(
            route="change_plan",
            message=message,
            source=response_source,
            understanding_source="ai" if understanding_source == "ai" else "fallback",
            question=sentence,
            changed=changes,
        )
        return self._campaign_out(record)

    def _change_plan(
        self,
        record: dict[str, Any],
        sentence: str,
        interpretation: MessageInterpretation | None = None,
        interpretation_source: str | None = None,
    ) -> CampaignOut:
        source = "ai" if interpretation_source == "ai" else "fallback"
        parsed, changes = intent_parser.apply_refinement(
            record["parsed"], sentence, interpretation, source if interpretation else None
        )
        self._validate_constraints(parsed)
        previous = record["revisions"][-1]
        revision = self._build_revision(
            parsed,
            previous_revision=previous,
            change_summary=" ".join(changes),
        )
        return self._commit_revision(
            record, sentence, parsed, revision, changes, interpretation_source or "fallback"
        )

    def refine_campaign(self, campaign_id: str, sentence: str) -> CampaignOut:
        record = self._campaigns.get(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        cleaned = " ".join(sentence.strip().split())
        interpretation, interpretation_source = intent_parser.interpret_message(
            cleaned, record["parsed"].brief
        )
        action = interpretation.action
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
            return self._change_plan(record, cleaned, interpretation, interpretation_source)
        return self._answer_message(
            record, campaign_id, cleaned, understanding_source=interpretation_source
        )

    def approve_campaign(self, campaign_id: str) -> CampaignApproveResponse:
        record = self._campaigns.get(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        current = record["revisions"][-1]
        current.approved = True
        current.approved_at = datetime.now(UTC)
        record["approval_message"] = (
            f"Approved revision v{current.version} "
            f"({len(current.selected_creator_ids)} creators, "
            f"₹{current.allocated_inr:,.0f} simulated spend)."
        )
        return CampaignApproveResponse(
            campaign_id=campaign_id,
            approved_revision_id=current.revision_id,
            message=record["approval_message"],
            revisions=self._revision_summaries(record["revisions"]),
        )

    def reset(self) -> None:
        self._campaigns.clear()
