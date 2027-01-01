"""Deterministic explanations for plan choices, trade-offs and falsification."""

from __future__ import annotations

from app.schemas.campaign import (
    AuditorOut,
    ConflictOut,
    CreatorPlanItem,
    GivenUpOut,
    HistoryComparison,
    OpportunityCostItem,
    PlanRevision,
    PredictionOut,
    RecommendationOut,
    TrendOut,
    WhyNotItem,
)

MAX_LISTED_EXAMPLES = 5


def _examples_suffix(count: int, shown_ids: list[str]) -> str:
    if count <= len(shown_ids):
        return ""
    return f" {count - len(shown_ids)} more not listed."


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
        if item.selected or item.selection_status == "filtered_out_by_relevance":
            continue
        substitution = None
        if item.selection_status == "excluded":
            reason = item.status_reason or (
                "Excluded by your instruction; it cannot be selected in this revision."
            )
        elif item.selection_status == "blocked_by_conflict_cap":
            reason = (
                item.conflict.message
                or "Held out of the plan with a ₹0 conflict spend cap pending human review; "
                "verify before paying."
            )
        elif item.conflict.override_applied:
            reason = item.status_reason or (
                "Manager override applied so the ₹0 conflict hold is lifted and the creator is "
                "eligible, but it was still not selected under the current constraints."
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
        item
        for item in items
        if not item.selected
        and item.selection_status not in ("excluded", "filtered_out_by_relevance")
    ]
    unselected_sorted = sorted(unselected, key=lambda item: item.predicted_views, reverse=True)
    opportunity_cost = [
        OpportunityCostItem(
            creator_id=item.creator_id,
            category_name=item.category_name,
            predicted_views=item.predicted_views,
            simulated_price_inr=item.simulated_price_inr,
            why=(
                item.status_reason
                if item.selection_status == "not_selected"
                else "Held out by the ₹0 auditor conflict cap pending human review; "
                "verify before paying."
            ),
        )
        for item in unselected_sorted[:4]
    ]

    dropped_all: list[dict] = []
    added_all: list[dict] = []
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
                dropped_all.append(
                    {
                        "creator_id": cid,
                        "category_name": prev.category_name,
                        "predicted_views": prev.predicted_views,
                        "allocation_inr": prev.allocation_inr,
                    }
                )
        for cid, curr in curr_selected.items():
            if cid not in prev_selected:
                added_all.append(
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
        dropped_examples = dropped_all[:MAX_LISTED_EXAMPLES]
        remaining_examples = MAX_LISTED_EXAMPLES - len(dropped_examples)
        added_examples = added_all[: max(0, remaining_examples)]
        if dropped_all:
            dropped_text = ", ".join(
                f"{d['creator_id']} (₹{d['allocation_inr']:,.0f})" for d in dropped_examples
            )
            parts.append(
                f"Sacrificed {len(dropped_all)} creator(s)"
                + (f"; examples: {dropped_text}" if dropped_text else "")
                + "."
                + _examples_suffix(len(dropped_all), [d["creator_id"] for d in dropped_examples])
            )
        if added_all:
            added_text = ", ".join(
                f"{a['creator_id']} (₹{a['allocation_inr']:,.0f})" for a in added_examples
            )
            parts.append(
                f"Added {len(added_all)} creator(s)"
                + (f"; examples: {added_text}" if added_text else "")
                + "."
                + _examples_suffix(len(added_all), [a["creator_id"] for a in added_examples])
            )
        if not dropped_all and not added_all:
            parts.append("Selected creator set unchanged; only constraints/explanations changed.")
        if abs(views_delta) < 0.5:
            parts.append(
                f"Predicted total views are unchanged at {predicted_total_views:,.0f} "
                "(prediction estimate, approximate day-7 proxy)."
            )
        else:
            direction = "increased" if views_delta > 0 else "decreased"
            parts.append(
                f"Predicted total views {direction} by {abs(views_delta):,.0f} to "
                f"{predicted_total_views:,.0f} (prediction estimate, approximate day-7 proxy)."
            )
        summary = " ".join(parts)

    return GivenUpOut(
        summary=summary,
        dropped_creators=dropped_all[:MAX_LISTED_EXAMPLES],
        added_creators=added_all[:MAX_LISTED_EXAMPLES],
        dropped_count=len(dropped_all),
        added_count=len(added_all),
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
        examples = insufficient[:MAX_LISTED_EXAMPLES]
        evidence.append(
            f"Insufficient creator history for {len(insufficient)} selected creator(s); examples: "
            + ", ".join(examples)
            + "."
            + _examples_suffix(len(insufficient), examples)
            + " If those creators underperform comparable creators with "
            "≥3 completed earlier videos, the metadata-only predictions would be challenged."
        )
    flagged = [item.creator_id for item in selected if item.auditor.review_required]
    if flagged:
        examples = flagged[:MAX_LISTED_EXAMPLES]
        evidence.append(
            f"Human review of unusual patterns for {len(flagged)} selected creator(s); examples: "
            + ", ".join(examples)
            + "."
            + _examples_suffix(len(flagged), examples)
            + " Review could confirm or clear the flags; confirmation would change the allocation."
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


def build_recommendation(
    *,
    creator_id: str,
    selected: bool,
    status_reason: str,
    prediction: PredictionOut,
    history: HistoryComparison,
    auditor: AuditorOut,
    trend: TrendOut,
    conflict: ConflictOut,
    trend_multiplier: float,
) -> RecommendationOut:
    """Build the required per-creator recommendation explanation fields."""
    why_parts: list[str] = []
    if selected:
        why_parts.append(status_reason)
        if auditor.brand_fit_reason:
            why_parts.append(auditor.brand_fit_reason)
        if trend.matched:
            why_parts.append(
                f"Trend planning assumption multiplier {trend_multiplier:.2f} for topic "
                f"'{trend.topic_label}' (not a views prediction)."
            )
    else:
        why_parts.append(status_reason)
    why = " ".join(part for part in why_parts if part)

    lower = float(prediction.lower_views)
    upper = float(prediction.upper_views)
    predicted = float(prediction.predicted_views)
    predicted_range_text = (
        f"{lower:,.0f}–{upper:,.0f} views (80% interval; point estimate {predicted:,.0f}; "
        f"{prediction.target_label})"
    )
    earlier_posts = int(history.history_count)
    if history.sufficient_history:
        earlier_posts_note = (
            f"{earlier_posts} earlier completed post(s) with approximate day-7 proxy outcomes."
        )
    elif earlier_posts > 0:
        earlier_posts_note = (
            f"{earlier_posts} earlier completed post(s) available (limited: fewer than 3); "
            "the prediction relies mainly on metadata features."
        )
    else:
        earlier_posts_note = (
            "0 earlier completed posts available; the prediction relies on metadata features only."
        )

    if conflict.active:
        if conflict.override_applied:
            main_risk = (
                "Manager confirmed a human review override of the ₹0 conflict hold for "
                f"'{conflict.topic_label}', so the creator is eligible again. Original risk "
                "remains: rising topic attention while Campaign Auditor flags "
                f"{' '.join(auditor.flags) or 'an unusual pattern'}. Verify before paying; "
                "this is a review flag, not an accusation."
            )
        else:
            main_risk = (
                f"Disagreement rule active: Trend Scout shows rising attention for "
                f"'{conflict.topic_label}' while Campaign Auditor flags "
                f"{' '.join(auditor.flags) or 'an unusual pattern'}. The creator is held out "
                "of the plan with a ₹0 conflict spend cap until a human review is confirmed; "
                "verify before paying. This is a review flag, not an accusation."
            )
    elif auditor.review_required:
        main_risk = (
            "Campaign Auditor review flag: "
            + " ".join(auditor.flags)
            + " This is a review signal, not an accusation."
        )
    elif not history.sufficient_history:
        main_risk = (
            f"Insufficient history: only {earlier_posts} earlier completed post(s); "
            "the prediction relies on metadata features and carries wider uncertainty."
        )
    elif trend.matched and trend.direction == "declining":
        main_risk = (
            f"Trend Scout forecasts declining Wikipedia attention for '{trend.topic_label}' "
            f"({trend.growth_pct_14d:+.1f}% 14-day forecast; attention proxy only)."
        )
    else:
        main_risk = (
            f"Model uncertainty: the 80% interval spans {lower:,.0f}–{upper:,.0f} views on an "
            "approximate day-7 proxy; actual campaign outcomes may differ."
        )

    prove_wrong = (
        f"If realised new-post views fall below the 80% lower bound of {lower:,.0f} views "
        f"({prediction.target_label}), the case for {creator_id}'s allocation weakens and the "
        "prediction/plan should be revised."
    )
    if auditor.review_required:
        prove_wrong += (
            " Human review confirming the flagged unusual pattern would also invalidate the "
            "case for paying without verification."
        )
    elif not history.sufficient_history:
        prove_wrong += (
            " If comparable creators with at least 3 earlier completed posts outperform this "
            "metadata-only prediction, the recommendation should be revisited."
        )
    return RecommendationOut(
        why=why,
        predicted_range_low_views=lower,
        predicted_range_high_views=upper,
        predicted_range_text=predicted_range_text,
        earlier_posts=earlier_posts,
        earlier_posts_note=earlier_posts_note,
        main_risk=main_risk,
        what_would_prove_it_wrong=prove_wrong,
    )
