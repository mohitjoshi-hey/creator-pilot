"""Computed-value answers, numeric grounding and safe fallback messages."""

from __future__ import annotations

import math
import re
from typing import Any

from app.schemas.campaign import CampaignBrief, CreatorPlanItem, PlanRevision

CREATOR_ID_RE = re.compile(r"\bCP-\d{3,5}\b", re.I)
_NUMBER_TOKEN_RE = re.compile(
    r"(?<![\w])(-?\d[\d,]*(?:\.\d+)?)(?:\s*(lakhs?|lacs?|crores?|cr|thousand|k|l|%))?(?![\w])",
    re.I,
)
_CONTEXT_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _add_number(values: set[float], value: float) -> None:
    if not math.isfinite(value):
        return
    values.add(float(value))
    values.add(abs(float(value)))
    if 0 <= abs(value) <= 1:
        values.add(abs(float(value)) * 100.0)


def _collect_context_numbers(value: Any, values: set[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        _add_number(values, float(value))
        return
    if isinstance(value, str):
        for token in _CONTEXT_NUMBER_RE.findall(value):
            try:
                _add_number(values, float(token.replace(",", "")))
            except ValueError:
                continue
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _collect_context_numbers(key, values)
            _collect_context_numbers(item, values)
        return
    if isinstance(value, (list, tuple, set)):
        for item in value:
            _collect_context_numbers(item, values)
        return
    if hasattr(value, "model_dump"):
        _collect_context_numbers(value.model_dump(mode="json"), values)


def _normalize_number_token(token: str, unit: str | None) -> float:
    value = float(token.replace(",", ""))
    if not unit:
        return value
    unit_l = unit.lower()
    if unit_l.startswith("crore") or unit_l == "cr":
        return value * 10_000_000.0
    if unit_l.startswith("lakh") or unit_l.startswith("lac") or unit_l == "l":
        return value * 100_000.0
    if unit_l in ("k", "thousand"):
        return value * 1_000.0
    return value


def numbers_are_grounded(text: str, context: Any) -> bool:
    """Reject any generated reply containing a number absent from the input context."""
    if not text or not text.strip():
        return False
    allowed: set[float] = set()
    _collect_context_numbers(context, allowed)
    if not allowed:
        return False
    for match in _NUMBER_TOKEN_RE.finditer(text):
        token, unit = match.group(1), match.group(2)
        candidate = _normalize_number_token(token, unit)
        if not any(math.isclose(candidate, item, rel_tol=1e-6, abs_tol=1e-6) for item in allowed):
            return False
    return True


def _revision_summary(revision: PlanRevision) -> dict[str, Any]:
    return {
        "revision_id": revision.revision_id,
        "version": revision.version,
        "budget_inr": revision.budget_inr,
        "allocated_inr": revision.allocated_inr,
        "remaining_inr": revision.remaining_inr,
        "predicted_total_views": revision.predicted_total_views,
        "lower_total_views": revision.lower_total_views,
        "upper_total_views": revision.upper_total_views,
        "total_range_note": revision.total_range_note,
        "selected_creator_ids": revision.selected_creator_ids,
        "pricing_label": revision.pricing_label,
        "prediction_label": revision.prediction_label,
        "target_label": revision.items[0].prediction.target_label if revision.items else "",
        "approved": revision.approved,
        "pool_size": revision.pool_size,
        "relevant_candidates": revision.relevant_candidates,
        "filtered_out_by_relevance": revision.filtered_out_by_relevance,
        "excluded_by_avoid": revision.excluded_by_avoid,
        "eligible_candidates": revision.eligible_candidates,
        "solve_time_ms": revision.solve_time_ms,
        "plan_time_ms": revision.plan_time_ms,
        "coverage_note": revision.coverage_note,
        "shortage_warnings": revision.shortage_warnings,
        "topic_coverage": revision.topic_coverage,
    }


def _item_context(item: CreatorPlanItem, revision: PlanRevision) -> dict[str, Any]:
    why_not = next(
        (entry for entry in revision.explanations.why_not if entry.creator_id == item.creator_id),
        None,
    )
    return {
        "creator_id": item.creator_id,
        "category_name": item.category_name,
        "tags": item.tags,
        "primary_topic": item.primary_topic,
        "topic_confidence": item.topic_confidence,
        "selection_status": item.selection_status,
        "status_reason": item.status_reason,
        "selected": item.selected,
        "allocation_inr": item.allocation_inr,
        "simulated_price_inr": item.simulated_price_inr,
        "pricing_label": item.pricing_label,
        "predicted_views": item.predicted_views,
        "lower_views": item.lower_views,
        "upper_views": item.upper_views,
        "value_per_rupee": item.value_per_rupee,
        "priority_weight": item.priority_weight,
        "prediction_label": item.prediction_label
        if hasattr(item, "prediction_label")
        else item.prediction.prediction_label,
        "target_label": item.prediction.target_label,
        "history_count": item.history.history_count,
        "sufficient_history": item.history.sufficient_history,
        "history_comparison": item.history.comparison,
        "brand_relevance": item.auditor.brand_relevance,
        "brand_relevance_reasons": item.auditor.brand_relevance_reasons,
        "brand_fit_reason": item.auditor.brand_fit_reason,
        "data_completeness": item.auditor.data_completeness,
        "data_completeness_note": item.auditor.data_completeness_note,
        "auditor_flags": item.auditor.flags,
        "auditor_review_required": item.auditor.review_required,
        "conflict_active": item.conflict.active,
        "conflict_message": item.conflict.message,
        "conflict_spend_cap_inr": item.conflict.spend_cap_inr,
        "why_not_reason": why_not.reason if why_not else None,
        "why_not_substitution": why_not.substitution if why_not else None,
    }


def _fallback_item_answer(
    item: CreatorPlanItem,
    revision: PlanRevision,
    question: str,
) -> str:
    why_not = next(
        (entry for entry in revision.explanations.why_not if entry.creator_id == item.creator_id),
        None,
    )
    asks_not = bool(re.search(r"\bwhy\s+not\b|\bnot\s+chosen\b|\bnot\s+selected\b", question, re.I))
    if item.selected and not asks_not:
        text = (
            f"{item.creator_id} is selected in revision v{revision.version}. "
            f"The model predicts {item.predicted_views:,.0f} views as an "
            f"{item.prediction.target_label} (80% interval {item.lower_views:,.0f}–"
            f"{item.upper_views:,.0f}) for a {item.pricing_label} allocation of "
            f"₹{item.allocation_inr:,.0f}. {item.status_reason} "
            f"Brand relevance is {item.auditor.brand_relevance:.2f}."
        )
        if item.auditor.brand_relevance_reasons:
            text += f" {item.auditor.brand_relevance_reasons[0]}"
        if item.auditor.flags:
            text += " Auditor flags are review signals, not fraud accusations: " + " ".join(
                item.auditor.flags
            )
        return text
    if item.selected and asks_not:
        text = (
            f"{item.creator_id} is actually selected in revision v{revision.version} with a "
            f"{item.pricing_label} allocation of ₹{item.allocation_inr:,.0f}. It was kept because "
            f"its priority-weighted predicted value within budget was higher than unselected "
            f"alternatives."
        )
        if item.auditor.flags:
            text += " It still carries review flags; verify before paying."
        return text
    reason = why_not.reason if why_not else item.status_reason
    text = (
        f"{item.creator_id} is not selected in revision v{revision.version}. {reason} "
        f"Its predicted outcome is {item.predicted_views:,.0f} views "
        f"({item.prediction.target_label}; 80% interval {item.lower_views:,.0f}–"
        f"{item.upper_views:,.0f}) at a {item.pricing_label} price of "
        f"₹{item.simulated_price_inr:,.0f}."
    )
    if why_not and why_not.substitution:
        text += f" {why_not.substitution}"
    if item.conflict.verify_before_paying:
        text += " Verify before paying; this is a review flag, not an accusation."
    return text


def _fallback_chosen_answer(item: CreatorPlanItem, revision: PlanRevision, assumed: bool) -> str:
    prefix = f"Assuming you mean {item.creator_id}: " if assumed else ""
    return prefix + _fallback_item_answer(item, revision, "why selected")


def _resolve_target_item(
    revision: PlanRevision, question: str, last_creator_id: str | None
) -> tuple[CreatorPlanItem | None, str | None, bool]:
    explicit = CREATOR_ID_RE.search(question)
    if explicit:
        creator_id = explicit.group(0).upper()
        item = next((entry for entry in revision.items if entry.creator_id == creator_id), None)
        return item, creator_id, False
    asks_creator = bool(
        re.search(
            r"\b(?:this one|that one|this creator|that creator|chosen one|first one|"
            r"pick(?:ed)? one|why did you choose|why was .* chosen)\b",
            question,
            re.I,
        )
    )
    if not asks_creator:
        return None, None, False
    if last_creator_id:
        item = next(
            (entry for entry in revision.items if entry.creator_id == last_creator_id), None
        )
        if item is not None and item.selected:
            return item, item.creator_id, True
    selected = sorted(
        (item for item in revision.items if item.selected),
        key=lambda item: (item.predicted_views, item.allocation_inr),
        reverse=True,
    )
    if selected:
        return selected[0], selected[0].creator_id, True
    return None, None, False


def build_question_answer(
    revision: PlanRevision,
    brief: CampaignBrief,
    question: str,
    last_creator_id: str | None = None,
) -> tuple[dict[str, Any], str, str | None]:
    """Return computed context, deterministic fallback answer and referenced creator ID."""
    context: dict[str, Any] = {
        "response_task": "Answer the manager's question about the current plan.",
        "revision": _revision_summary(revision),
        "brief": brief.model_dump(mode="json"),
        "given_up": revision.explanations.what_was_given_up.model_dump(mode="json"),
        "what_could_prove_this_wrong": revision.explanations.what_could_prove_this_wrong,
        "top_alternatives": [
            entry.model_dump(mode="json") for entry in revision.explanations.why_not[:8]
        ],
    }
    target, target_id, assumed = _resolve_target_item(revision, question, last_creator_id)
    if explicit := CREATOR_ID_RE.search(question):
        target_id = explicit.group(0).upper()
        if target is None:
            context["unrecognized_creator_id"] = target_id
            fallback = (
                f"{target_id} is not present in the current creator catalog, so I cannot "
                "compare it with this plan."
            )
            return context, fallback, target_id
    if target is not None:
        context["focus_creator"] = _item_context(target, revision)
        context["assumed_reference"] = assumed
        fallback = (
            _fallback_chosen_answer(target, revision, assumed)
            if assumed
            else _fallback_item_answer(target, revision, question)
        )
        return context, fallback, target_id

    lowered = question.lower()
    if re.search(
        r"\bhow\s+much\b.{0,60}\b(?:budget|spent|used|allocated|remaining|left)\b"
        r"|\bbudget\b.{0,30}\b(?:used|spent|remaining|left|utilisation|utilization)\b",
        lowered,
    ):
        allocated_pct = (
            round(revision.allocated_inr / revision.budget_inr * 100.0, 1)
            if revision.budget_inr > 0
            else 0.0
        )
        context["budget_usage"] = {
            "budget_inr": revision.budget_inr,
            "allocated_inr": revision.allocated_inr,
            "remaining_inr": revision.remaining_inr,
            "allocated_pct": allocated_pct,
            "pricing_label": revision.pricing_label,
        }
        fallback = (
            f"Revision v{revision.version} uses ₹{revision.allocated_inr:,.0f} of its "
            f"₹{revision.budget_inr:,.0f} budget ({allocated_pct:.1f}%), leaving "
            f"₹{revision.remaining_inr:,.0f} unallocated. Allocation figures are "
            f"{revision.pricing_label}."
        )
        return context, fallback, target_id
    if re.search(r"\b(?:given up|sacrific|opportunity cost|dropped|left out)\b", lowered):
        given = revision.explanations.what_was_given_up
        fallback = given.summary
        if given.opportunity_cost:
            slots = max(0, 5 - len(CREATOR_ID_RE.findall(fallback)))
            if slots:
                fallback += " Top alternatives: " + ", ".join(
                    f"{item.creator_id} ({item.category_name})"
                    for item in given.opportunity_cost[: min(4, slots)]
                )
                fallback += "."
        return context, fallback, target_id
    if re.search(r"\b(?:prove.*wrong|invalidate|what could change|falsif|wrong)\b", lowered):
        fallback = " ".join(revision.explanations.what_could_prove_this_wrong[:3])
        return context, fallback, target_id

    selected_items = sorted(
        (item for item in revision.items if item.selected),
        key=lambda item: (item.predicted_views, item.allocation_inr),
        reverse=True,
    )
    context["selected_creators"] = [_item_context(item, revision) for item in selected_items[:6]]
    top = selected_items[0] if selected_items else None
    target_label = context["revision"]["target_label"] or "APPROXIMATE DAY-7 PROXY"
    fallback = (
        f"Revision v{revision.version} selects {len(selected_items)} creators with "
        f"₹{revision.allocated_inr:,.0f} {revision.pricing_label} allocation against a "
        f"₹{revision.budget_inr:,.0f} budget. Predicted reach is "
        f"{revision.predicted_total_views:,.0f} views "
        f"(plain sum of per-creator 80% bounds {revision.lower_total_views:,.0f}–"
        f"{revision.upper_total_views:,.0f}, not a joint 80% plan interval; "
        f"{target_label})."
    )
    if top is not None:
        fallback += (
            f" The largest selected creator by predicted reach is {top.creator_id}: "
            f"{top.predicted_views:,.0f} views at ₹{top.allocation_inr:,.0f} "
            f"{top.pricing_label} allocation."
        )
    return context, fallback, target_id


def _bounded_examples(ids: list[str], limit: int = 5) -> tuple[int, list[str]]:
    return len(ids), ids[:limit]


def _more_not_listed(total: int, shown: int) -> str:
    if total <= shown:
        return ""
    return f" ({total - shown} more not listed)"


def build_change_context(
    previous: PlanRevision,
    current: PlanRevision,
    brief: CampaignBrief,
    changes: list[str],
    avoided_creator_ids: list[str],
) -> tuple[dict[str, Any], str]:
    given_up = current.explanations.what_was_given_up
    avoided_count = len(avoided_creator_ids)
    example_budget = 5
    avoided_examples = avoided_creator_ids[:example_budget]
    example_budget -= len(avoided_examples)
    dropped_examples = given_up.dropped_creators[: max(0, example_budget)]
    example_budget -= len(dropped_examples)
    added_examples = given_up.added_creators[: max(0, example_budget)]
    given_up_context = given_up.model_dump(mode="json")
    given_up_context["dropped_creators"] = dropped_examples
    given_up_context["added_creators"] = added_examples
    context: dict[str, Any] = {
        "response_task": (
            "Briefly explain what changed in this revised plan using counts and at most five "
            "example creator IDs, never a full removed-creator list. Use only context values."
        ),
        "manager_request": "Plan changed by the manager's instruction.",
        "changes": changes,
        "revision": _revision_summary(current),
        "previous_revision": _revision_summary(previous),
        "brief": brief.model_dump(mode="json"),
        "given_up": given_up_context,
        "avoided_creator_count": avoided_count,
        "avoided_example_creator_ids": avoided_examples,
        "top_alternatives": [
            entry.model_dump(mode="json") for entry in current.explanations.why_not[:6]
        ],
    }
    parts: list[str] = []
    if changes:
        parts.append(" ".join(changes))
    if avoided_count:
        example_text = ", ".join(avoided_examples)
        parts.append(
            f"Excluded by the avoid constraint: {avoided_count} creator(s)"
            + (f"; examples: {example_text}" if example_text else "")
            + "."
            + _more_not_listed(avoided_count, len(avoided_examples))
        )
    if given_up.dropped_count:
        dropped_text = ", ".join(
            f"{entry['creator_id']} (₹{float(entry['allocation_inr']):,.0f} SIMULATED)"
            for entry in dropped_examples
        )
        parts.append(
            f"Dropped from selection: {given_up.dropped_count} creator(s)"
            + (f"; examples: {dropped_text}" if dropped_text else "")
            + "."
            + _more_not_listed(given_up.dropped_count, len(dropped_examples))
        )
    if given_up.added_count:
        added_text = ", ".join(
            f"{entry['creator_id']} (₹{float(entry['allocation_inr']):,.0f} SIMULATED)"
            for entry in added_examples
        )
        parts.append(
            f"Added to selection: {given_up.added_count} creator(s)"
            + (f"; examples: {added_text}" if added_text else "")
            + "."
            + _more_not_listed(given_up.added_count, len(added_examples))
        )
    parts.append(
        f"Revision v{current.version} selects {len(current.selected_creator_ids)} creators "
        f"with ₹{current.allocated_inr:,.0f} {current.pricing_label} allocation against a "
        f"₹{current.budget_inr:,.0f} budget, predicting {current.predicted_total_views:,.0f} "
        f"views on an {context['revision']['target_label'] or 'APPROXIMATE DAY-7 PROXY'} "
        f"(plain sum of per-creator 80% bounds {current.lower_total_views:,.0f}–"
        f"{current.upper_total_views:,.0f}; not a joint 80% plan interval)."
    )
    return context, " ".join(parts)


def build_hypothetical_context(
    current: PlanRevision, hypothetical: PlanRevision, budget_inr: float
) -> tuple[dict[str, Any], str]:
    given_up = hypothetical.explanations.what_was_given_up
    example_budget = 5
    dropped_examples = given_up.dropped_creators[:example_budget]
    example_budget -= len(dropped_examples)
    added_examples = given_up.added_creators[: max(0, example_budget)]
    given_up_context = given_up.model_dump(mode="json")
    given_up_context["dropped_creators"] = dropped_examples
    given_up_context["added_creators"] = added_examples
    context: dict[str, Any] = {
        "response_task": (
            "Answer the manager's hypothetical budget question using only context values. "
            "State clearly that the saved plan is unchanged, using counts and at most five "
            "example creator IDs."
        ),
        "hypothetical_budget_inr": budget_inr,
        "hypothetical_revision": _revision_summary(hypothetical),
        "current_revision": _revision_summary(current),
        "saved_plan_unchanged": True,
        "hypothetical_given_up": given_up_context,
        "top_alternatives": [
            entry.model_dump(mode="json") for entry in hypothetical.explanations.why_not[:6]
        ],
    }
    fallback = (
        f"Hypothetical only: with a budget of ₹{budget_inr:,.0f}, the optimiser would select "
        f"{len(hypothetical.selected_creator_ids)} creators with a "
        f"₹{hypothetical.allocated_inr:,.0f} {hypothetical.pricing_label} allocation and predict "
        f"{hypothetical.predicted_total_views:,.0f} views (plain sum of per-creator 80% "
        f"bounds {hypothetical.lower_total_views:,.0f}–"
        f"{hypothetical.upper_total_views:,.0f}, not a joint 80% plan interval; "
        "approximate day-7 proxy). "
    )
    if given_up.dropped_count:
        dropped_text = ", ".join(str(entry["creator_id"]) for entry in dropped_examples)
        fallback += (
            f"Dropped in this hypothetical: {given_up.dropped_count} creator(s)"
            + (f"; examples: {dropped_text}" if dropped_text else "")
            + "."
            + _more_not_listed(given_up.dropped_count, len(dropped_examples))
            + " "
        )
    if given_up.added_count:
        added_text = ", ".join(str(entry["creator_id"]) for entry in added_examples)
        fallback += (
            f"Added in this hypothetical: {given_up.added_count} creator(s)"
            + (f"; examples: {added_text}" if added_text else "")
            + "."
            + _more_not_listed(given_up.added_count, len(added_examples))
            + " "
        )
    fallback += (
        f"The saved plan is unchanged at revision v{current.version} with a "
        f"₹{current.budget_inr:,.0f} budget."
    )
    return context, fallback


def build_go_live_what_if_context(
    current: PlanRevision,
    *,
    hypothetical_date: str,
    hypothetical_source: str,
    hypothetical_warnings: list[str],
    hypothetical_assessments: list[dict[str, Any]],
    current_assessments: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    """Answer a go-live timing what-if without changing or saving the plan."""
    current_go_live = {
        "date": current.go_live.date,
        "source": current.go_live.source,
        "assumption_note": current.go_live.assumption_note,
        "timing_assessments": current_assessments,
        "warnings": current.go_live.warnings,
    }
    hypothetical_go_live = {
        "date": hypothetical_date,
        "source": hypothetical_source,
        "timing_assessments": hypothetical_assessments,
        "warnings": hypothetical_warnings,
    }
    context: dict[str, Any] = {
        "response_task": (
            "Answer the manager's hypothetical go-live date question using only context "
            "values. State clearly that the saved plan and its creators are unchanged. "
            "Compare the current plan go-live date with the hypothetical date and mention "
            "any horizon, before-as-of or forecast-data warning. Wikipedia attention is an "
            "attention proxy only, not measured creator performance."
        ),
        "revision": _revision_summary(current),
        "current_go_live": current_go_live,
        "hypothetical_go_live": hypothetical_go_live,
        "saved_plan_unchanged": True,
    }

    def timing_lines(assessments: list[dict[str, Any]], warnings: list[str]) -> list[str]:
        lines = []
        for warning in dict.fromkeys(warnings):
            if warning and warning not in lines:
                lines.append(str(warning))
        statuses = []
        seen_statuses: set[str] = set()
        for assessment in assessments:
            label = str(assessment.get("topic_label") or assessment.get("topic_key") or "")
            raw_status = str(assessment.get("timing_status") or "")
            status = (
                raw_status.replace("_into_go_live", " into go-live")
                .replace("_before_go_live", " before go-live")
                .replace("_", " ")
            )
            entry = f"{label}: {status}" if label and status else ""
            if entry and entry not in seen_statuses:
                seen_statuses.add(entry)
                statuses.append(entry)
        if statuses:
            lines.append("Topic timing: " + "; ".join(statuses) + ".")
        return lines

    parts = [
        f"Hypothetical only: the saved plan v{current.version} is unchanged and still "
        f"assumes a go-live date of {current.go_live.date} "
        f"({current.go_live.source})."
    ]
    parts.append(
        f"If the go-live moved to {hypothetical_date}, the same selected creators remain "
        f"({len(current.selected_creator_ids)} creators with a "
        f"₹{current.allocated_inr:,.0f} {current.pricing_label} allocation); no creator or "
        "budget allocation changes automatically."
    )
    current_lines = timing_lines(current_assessments, list(current.go_live.warnings))
    if current_lines:
        parts.append(
            f"Current timing outcome for {current.go_live.date}: " + " ".join(current_lines)
        )
    else:
        parts.append(
            f"No topic timing warning or assessment is available for the current go-live "
            f"date {current.go_live.date}."
        )
    hypothetical_lines = timing_lines(hypothetical_assessments, hypothetical_warnings)
    if hypothetical_lines:
        parts.append(
            f"Requested timing outcome for {hypothetical_date}: " + " ".join(hypothetical_lines)
        )
    else:
        parts.append(
            f"No topic timing assessment is available for {hypothetical_date} from the "
            "14-day Trend Scout forecast."
        )
    parts.append(
        "Trend timing uses Wikipedia pageview attention as a proxy only; it does not "
        "predict creator views."
    )
    return context, " ".join(parts)


def build_approval_context(
    revision: PlanRevision, approved: bool, message: str | None = None
) -> tuple[dict[str, Any], str]:
    context: dict[str, Any] = {
        "response_task": "Respond to the manager's approval request using only context values.",
        "revision": _revision_summary(revision),
        "approved": approved,
        "approval_message": message,
    }
    if approved:
        fallback = message or f"Revision v{revision.version} is approved."
    else:
        fallback = (
            f"Revision v{revision.version} is ready for approval: "
            f"{len(revision.selected_creator_ids)} selected creators, "
            f"₹{revision.allocated_inr:,.0f} {revision.pricing_label} allocation against a "
            f"₹{revision.budget_inr:,.0f} budget, and {revision.predicted_total_views:,.0f} "
            f"predicted views (plain sum of per-creator 80% bounds "
            f"{revision.lower_total_views:,.0f}–{revision.upper_total_views:,.0f}, not a joint "
            f"80% plan interval; approximate day-7 proxy). Chat messages cannot approve this "
            "plan; click the Approve plan button to confirm this revision."
        )
    return context, fallback
