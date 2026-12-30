"""Deterministic explanations for plan choices, trade-offs and falsification."""

from __future__ import annotations

from app.schemas.campaign import (
    CreatorPlanItem,
    GivenUpOut,
    OpportunityCostItem,
    PlanRevision,
    WhyNotItem,
)


def build_why_not(
    items: list[CreatorPlanItem],
    budget_inr: float,
    total_allocated_inr: float,
) -> list[WhyNotItem]:
    selected = [item for item in items if item.selected]
    lowest_selected = min(selected, key=lambda item: item.value_per_rupee) if selected else None
    slack = max(0.0, budget_inr - total_allocated_inr)
    why_not: list[WhyNotItem] = []
    for item in items:
        if item.selected:
            continue
        substitution = None
        if item.selection_status == "excluded":
            reason = "Excluded by your instruction; it cannot be selected in this revision."
        elif item.selection_status == "blocked_by_conflict_cap":
            reason = (
                item.conflict.message
                or "Blocked by the auditor conflict spend cap; verify before paying."
            )
        elif item.simulated_price_inr > budget_inr:
            reason = (
                f"Simulated price ₹{item.simulated_price_inr:,.0f} exceeds the entire "
                f"campaign budget ₹{budget_inr:,.0f}."
            )
        else:
            over = max(0.0, total_allocated_inr + item.simulated_price_inr - budget_inr)
            reason = (
                "Not selected: the budget was allocated to creators with higher "
                "priority-weighted predicted views per rupee."
            )
            if over > 0:
                reason += f" Adding it would require about ₹{over:,.0f} more budget."
            if lowest_selected is not None:
                delta_views = item.predicted_views - lowest_selected.predicted_views
                substitution = (
                    f"To stay within budget it could replace {lowest_selected.creator_id} "
                    f"(lowest value per rupee among selected); predicted views change by "
                    f"{delta_views:+,.0f} (approximate day-7 proxy)."
                )
            elif slack >= item.simulated_price_inr:
                substitution = "It fits within remaining budget but has lower model value."
        why_not.append(
            WhyNotItem(
                creator_id=item.creator_id,
                category_name=item.category_name,
                reason=reason,
                selection_status=item.selection_status,
                predicted_views=item.predicted_views,
                simulated_price_inr=item.simulated_price_inr,
                value_per_rupee=round(item.value_per_rupee, 3),
                substitution=substitution,
                conflict_verify=item.conflict.verify_before_paying,
            )
        )
    why_not.sort(key=lambda item: item.predicted_views, reverse=True)
    return why_not


def build_given_up(
    items: list[CreatorPlanItem],
    budget_inr: float,
    total_allocated_inr: float,
    predicted_total_views: float,
    previous_revision: PlanRevision | None,
) -> GivenUpOut:
    selected = [item for item in items if item.selected]
    unselected = [
        item for item in items if not item.selected and item.selection_status != "excluded"
    ]
    unselected_sorted = sorted(unselected, key=lambda item: item.predicted_views, reverse=True)
    opportunity_cost = [
        OpportunityCostItem(
            creator_id=item.creator_id,
            category_name=item.category_name,
            predicted_views=item.predicted_views,
            simulated_price_inr=item.simulated_price_inr,
            why=(
                "Left out by budget trade-off; "
                f"predicted value per simulated rupee is {item.value_per_rupee:.2f}."
                if item.selection_status == "not_selected"
                else "Blocked by auditor conflict cap; verify before paying."
            ),
        )
        for item in unselected_sorted[:4]
    ]

    dropped: list[dict] = []
    added: list[dict] = []
    budget_delta = 0.0
    views_delta = 0.0
    if previous_revision is None:
        summary = (
            f"Initial allocation spends ₹{total_allocated_inr:,.0f} of ₹{budget_inr:,.0f} "
            f"on {len(selected)} creators. The main trade-off is budget concentration: "
            f"{len(unselected)} creators were left out; top alternatives are listed below. "
            f"Remaining budget ₹{max(0.0, budget_inr - total_allocated_inr):,.0f} is not spent."
        )
    else:
        prev_selected = {item.creator_id: item for item in previous_revision.items if item.selected}
        curr_selected = {item.creator_id: item for item in selected}
        for cid, prev in prev_selected.items():
            if cid not in curr_selected:
                dropped.append(
                    {
                        "creator_id": cid,
                        "category_name": prev.category_name,
                        "predicted_views": prev.predicted_views,
                        "allocation_inr": prev.allocation_inr,
                    }
                )
        for cid, curr in curr_selected.items():
            if cid not in prev_selected:
                added.append(
                    {
                        "creator_id": cid,
                        "category_name": curr.category_name,
                        "predicted_views": curr.predicted_views,
                        "allocation_inr": curr.allocation_inr,
                    }
                )
        budget_delta = budget_inr - previous_revision.budget_inr
        views_delta = predicted_total_views - previous_revision.predicted_total_views
        parts = []
        if abs(budget_delta) > 1e-9:
            verb = "reduced" if budget_delta < 0 else "increased"
            parts.append(
                f"Budget {verb} by ₹{abs(budget_delta):,.0f} "
                f"(₹{previous_revision.budget_inr:,.0f} → ₹{budget_inr:,.0f})."
            )
        if dropped:
            parts.append(
                "Sacrificed: "
                + ", ".join(f"{d['creator_id']} (₹{d['allocation_inr']:,.0f})" for d in dropped)
                + "."
            )
        if added:
            parts.append(
                "Added: "
                + ", ".join(f"{a['creator_id']} (₹{a['allocation_inr']:,.0f})" for a in added)
                + "."
            )
        if not dropped and not added:
            parts.append("Selected creator set unchanged; only constraints/explanations changed.")
        parts.append(
            f"Predicted total views changed by {views_delta:+,.0f} "
            f"(prediction estimate, approximate day-7 proxy)."
        )
        summary = " ".join(parts)

    return GivenUpOut(
        summary=summary,
        dropped_creators=dropped,
        added_creators=added,
        budget_delta_inr=round(budget_delta, 2),
        predicted_views_delta=round(views_delta, 2),
        opportunity_cost=opportunity_cost,
    )


def build_could_prove_wrong(
    items: list[CreatorPlanItem],
    predictor_mode: str,
    as_of_date: str,
) -> list[str]:
    selected = sorted(
        [item for item in items if item.selected],
        key=lambda item: item.allocation_inr,
        reverse=True,
    )
    evidence: list[str] = []
    if predictor_mode == "trained_model":
        evidence.append(
            "The target is an APPROXIMATE day-7 proxy, not verified day-7 views. "
            "If realised views systematically fall outside the stated 80% intervals on new posts, "
            "the model and plan should be revised."
        )
    else:
        evidence.append(
            "Predictions are DUMMY placeholders. Any realised data contradicting them "
            "would invalidate the plan; replace with the trained model before decisions."
        )
    for item in selected[:3]:
        evidence.append(
            f"If {item.creator_id} delivers fewer than its 80% lower bound of "
            f"{item.lower_views:,.0f} views (approximate day-7 proxy), the case for its "
            f"₹{item.allocation_inr:,.0f} simulated allocation weakens."
        )
    insufficient = [item.creator_id for item in selected if not item.history.sufficient_history]
    if insufficient:
        evidence.append(
            "Insufficient creator history for "
            + ", ".join(insufficient[:4])
            + ("…" if len(insufficient) > 4 else "")
            + ". If those creators underperform comparable creators with "
            "≥3 completed earlier videos, the metadata-only predictions would be challenged."
        )
    flagged = [item.creator_id for item in selected if item.auditor.review_required]
    if flagged:
        evidence.append(
            "Human review of unusual patterns for "
            + ", ".join(flagged)
            + " could confirm or clear the flags; confirmation would change the allocation."
        )
    evidence.append(
        f"Trend Scout uses Wikipedia pageview attention as a proxy as of {as_of_date}. "
        "If that attention growth does not translate into creator audience growth or campaign "
        "conversions, the topic signal is invalid for planning."
    )
    evidence.append(
        "All creator prices are SIMULATED, not market quotations. If real quotes exceed the "
        "simulated prices enough to change affordability, the optimal allocation would change."
    )
    return evidence
