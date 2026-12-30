"""Campaign orchestrator tying parsing, agents, optimisation and explanations."""

from __future__ import annotations

from datetime import UTC, datetime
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
    CampaignApproveResponse,
    CampaignOut,
    ConflictOut,
    CreatorPlanItem,
    ExplanationsOut,
    ParsedIntent,
    PlanConstraints,
    PlanRevision,
    RevisionSummary,
)
from app.services import campaign_auditor, explanations, influencer_intel, intent_parser
from app.services.catalog import list_creators
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import Predictor, get_predictor
from app.services.pricing import simulated_price_inr
from app.services.trend_scout import get_trend_report, match_creator_to_trend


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
        creators = list_creators()
        items_partial: list[dict[str, Any]] = []
        candidates: list[OptimizerCandidate] = []

        for creator in creators:
            creator_id = creator["id"]
            prediction = influencer_intel.predict_creator(self.predictor, creator)
            history = influencer_intel.compare_with_history(creator, prediction)
            auditor = campaign_auditor.audit_creator(creator, parsed.priorities)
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
            priority_weight = 1.0 + 0.35 * auditor.brand_relevance
            mandatory = creator_id in parsed.included_creators
            excluded = creator_id in parsed.excluded_creators
            candidates.append(
                OptimizerCandidate(
                    creator_id=creator_id,
                    price_inr=price,
                    predicted_views=prediction.predicted_views,
                    priority_weight=priority_weight,
                    mandatory=mandatory,
                    excluded=excluded,
                    spend_cap_inr=spend_cap,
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
                }
            )

        result = solve_campaign(candidates, parsed.budget_inr)
        selected_set = set(result.selected_ids)
        blocked_set = set(result.blocked_ids)

        items: list[CreatorPlanItem] = []
        for entry in items_partial:
            creator = entry["creator"]
            creator_id = creator["id"]
            prediction = entry["prediction"]
            auditor = entry["auditor"]
            conflict = entry["conflict"]
            price = entry["price"]
            selected = creator_id in selected_set
            if creator_id in parsed.excluded_creators:
                status = "excluded"
                status_reason = "Excluded by manager constraint."
            elif creator_id in blocked_set:
                status = "blocked_by_conflict_cap"
                status_reason = (
                    "Blocked because its simulated price exceeds the auditor conflict spend cap; "
                    "verify before paying."
                )
            elif selected:
                status = "selected"
                status_reason = (
                    "Mandatory inclusion by manager constraint."
                    if creator_id in parsed.included_creators
                    else "Selected by PuLP optimisation for high priority-weighted "
                    "predicted value within budget."
                )
            else:
                status = "not_selected"
                status_reason = (
                    "Not selected: lower priority-weighted predicted value per simulated rupee "
                    "under the budget constraint."
                )
            items.append(
                CreatorPlanItem(
                    creator_id=creator_id,
                    category_id=int(creator["category_id"]),
                    category_name=creator["category_name"],
                    tags=list(creator.get("tags", [])),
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
        version = 1 if previous_revision is None else previous_revision.version + 1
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
                excluded_creators=list(parsed.excluded_creators),
                included_creators=list(parsed.included_creators),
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
        }
        self._campaigns[campaign_id] = record
        return self._campaign_out(record)

    def get_campaign(self, campaign_id: str) -> CampaignOut:
        record = self._campaigns.get(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        return self._campaign_out(record)

    def refine_campaign(self, campaign_id: str, sentence: str) -> CampaignOut:
        record = self._campaigns.get(campaign_id)
        if not record:
            raise KeyError(campaign_id)
        parsed, changes = intent_parser.apply_refinement(record["parsed"], sentence)
        self._validate_constraints(parsed)
        previous = record["revisions"][-1]
        change_summary = " ".join(changes)
        revision = self._build_revision(
            parsed,
            previous_revision=previous,
            change_summary=change_summary,
        )
        record["parsed"] = parsed
        record["revisions"].append(revision)
        record["approval_message"] = None
        return self._campaign_out(record)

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
