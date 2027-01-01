"""PuLP campaign optimisation with relevance filtering and budget-share constraints."""

from __future__ import annotations

from dataclasses import dataclass, field

import pulp

from app.core.formatting import format_inr


@dataclass
class OptimizerCandidate:
    creator_id: str
    price_inr: float
    predicted_views: float
    priority_weight: float
    mandatory: bool = False
    excluded: bool = False
    spend_cap_inr: float | None = None
    relevant: bool = True
    supported_by_metadata: bool = True


@dataclass
class OptimizerResult:
    selected_ids: list[str]
    blocked_ids: list[str]
    allocations_inr: dict[str, float]
    total_allocated_inr: float
    remaining_inr: float
    objective_score: float
    solver_status: str
    filtered_by_relevance_ids: list[str] = field(default_factory=list)
    blocked_by_max_share_ids: list[str] = field(default_factory=list)
    available_candidate_count: int = 0
    effective_minimum_creators: int = 0
    selected_unsupported_ids: list[str] = field(default_factory=list)


def solve_campaign(
    candidates: list[OptimizerCandidate],
    budget_inr: float,
    *,
    max_budget_share_per_creator: float = 1.0,
    minimum_creators: int = 1,
) -> OptimizerResult:
    if budget_inr <= 0:
        raise ValueError("Campaign budget must be greater than zero.")
    if not candidates:
        raise ValueError("No creator candidates available for optimisation.")
    if not 0 < max_budget_share_per_creator <= 1:
        raise ValueError("Maximum budget share per creator must be between 0 and 1.")
    if minimum_creators < 1:
        raise ValueError("Minimum number of creators must be at least 1.")

    mandatory_ids = [c.creator_id for c in candidates if c.mandatory]
    excluded_ids = [c.creator_id for c in candidates if c.excluded]
    overlap = sorted(set(mandatory_ids).intersection(excluded_ids))
    if overlap:
        raise ValueError(f"Creator cannot be both mandatory and excluded: {', '.join(overlap)}")

    filtered_by_relevance_ids = [
        c.creator_id for c in candidates if not c.relevant and not c.mandatory
    ]
    relevant_active = [c for c in candidates if c.relevant or c.mandatory]

    blocked_ids = [
        c.creator_id
        for c in relevant_active
        if c.spend_cap_inr is not None and c.price_inr > c.spend_cap_inr + 1e-9
    ]
    mandatory_blocked = sorted(set(mandatory_ids).intersection(blocked_ids))
    if mandatory_blocked:
        raise ValueError(
            "Mandatory creator held by the ₹0 auditor conflict hold pending human review: "
            f"{', '.join(mandatory_blocked)}. Confirm a human review override first or remove "
            "mandatory inclusion."
        )

    max_share_cap = budget_inr * max_budget_share_per_creator
    mandatory_over_share = sorted(
        c.creator_id for c in relevant_active if c.mandatory and c.price_inr > max_share_cap + 1e-9
    )
    if mandatory_over_share:
        raise ValueError(
            "Mandatory creator price exceeds the maximum budget share per creator "
            f"({max_budget_share_per_creator:.0%} of budget): {', '.join(mandatory_over_share)}. "
            "Raise the share assumption or remove the mandatory inclusion."
        )
    blocked_by_max_share_ids = [
        c.creator_id
        for c in relevant_active
        if not c.mandatory
        and not c.excluded
        and c.creator_id not in blocked_ids
        and c.price_inr > max_share_cap + 1e-9
    ]
    blocked_by_max_share_set = set(blocked_by_max_share_ids)
    blocked_set = set(blocked_ids)

    mandatory_cost = sum(c.price_inr for c in relevant_active if c.mandatory)
    if mandatory_cost > budget_inr + 1e-9:
        raise ValueError(
            f"Mandatory creators cost {format_inr(mandatory_cost)}, exceeding budget "
            f"{format_inr(budget_inr)}."
        )

    available = [
        c
        for c in relevant_active
        if not c.excluded
        and c.creator_id not in blocked_set
        and c.creator_id not in blocked_by_max_share_set
    ]
    if not available:
        return OptimizerResult(
            selected_ids=[],
            blocked_ids=blocked_ids,
            allocations_inr={},
            total_allocated_inr=0.0,
            remaining_inr=budget_inr,
            objective_score=0.0,
            solver_status="No eligible relevant creators",
            filtered_by_relevance_ids=filtered_by_relevance_ids,
            blocked_by_max_share_ids=blocked_by_max_share_ids,
            available_candidate_count=0,
            effective_minimum_creators=0,
        )

    affordable_count = 0
    running_cost = 0.0
    for price in sorted(c.price_inr for c in available):
        if running_cost + price > budget_inr + 1e-9:
            break
        running_cost += price
        affordable_count += 1
    effective_minimum = min(minimum_creators, affordable_count)
    unsupported = [c for c in available if not c.supported_by_metadata]

    def build_problem(sense: int) -> tuple[pulp.LpProblem, dict[str, pulp.LpVariable]]:
        problem = pulp.LpProblem("creator_pilot_campaign", sense)
        variables = {
            c.creator_id: problem.add_variable(
                f"select_{c.creator_id.replace('-', '_')}", cat="Binary"
            )
            for c in available
        }
        problem.addConstraint(
            pulp.lpSum(c.price_inr * variables[c.creator_id] for c in available) <= budget_inr,
            name="budget",
        )
        if effective_minimum > 0:
            problem.addConstraint(
                pulp.lpSum(variables[c.creator_id] for c in available) >= effective_minimum,
                name="minimum_creators",
            )
        for c in available:
            if c.mandatory:
                problem.addConstraint(
                    variables[c.creator_id] == 1, name=f"mandatory_{c.creator_id}"
                )
            if c.spend_cap_inr is not None:
                problem.addConstraint(
                    c.price_inr * variables[c.creator_id] <= c.spend_cap_inr,
                    name=f"cap_{c.creator_id}",
                )
        return problem, variables

    max_unsupported = 0
    if unsupported:
        support_problem, support_x = build_problem(pulp.LpMinimize)
        support_problem.setObjective(pulp.lpSum(support_x[c.creator_id] for c in unsupported))
        support_result = support_problem.solve(pulp.getSolver("HiGHS", msg=False))
        support_status = str(getattr(support_result, "status_str", "")) or str(
            getattr(support_result, "status", "")
        )
        if support_status != "Optimal":
            raise ValueError(
                f"Optimisation could not find an optimal plan (status: {support_status})."
            )
        max_unsupported = round(
            sum(float(support_x[c.creator_id].value() or 0.0) for c in unsupported)
        )

    problem, x = build_problem(pulp.LpMaximize)
    problem.setObjective(
        pulp.lpSum(c.predicted_views * c.priority_weight * x[c.creator_id] for c in available)
    )
    if unsupported:
        problem.addConstraint(
            pulp.lpSum(x[c.creator_id] for c in unsupported) <= max_unsupported,
            name="prefer_metadata_supported_creators",
        )

    solver = pulp.getSolver("HiGHS", msg=False)
    result = problem.solve(solver)
    status = str(getattr(result, "status_str", "")) or str(getattr(result, "status", ""))
    if status != "Optimal":
        raise ValueError(f"Optimisation could not find an optimal plan (status: {status}).")

    selected_ids = [
        c.creator_id
        for c in available
        if x[c.creator_id].value() is not None and x[c.creator_id].value() > 0.5
    ]
    price_by_id = {c.creator_id: c.price_inr for c in available}
    score_by_id = {c.creator_id: c.predicted_views * c.priority_weight for c in available}
    supported_by_id = {c.creator_id: c.supported_by_metadata for c in available}
    selected_sorted = sorted(
        selected_ids,
        key=lambda cid: (price_by_id[cid], score_by_id[cid]),
        reverse=True,
    )
    total_allocated = sum(price_by_id[cid] for cid in selected_sorted)
    objective_score = sum(score_by_id[cid] for cid in selected_sorted)
    return OptimizerResult(
        selected_ids=selected_sorted,
        blocked_ids=blocked_ids,
        allocations_inr={cid: price_by_id[cid] for cid in selected_sorted},
        total_allocated_inr=total_allocated,
        remaining_inr=max(0.0, budget_inr - total_allocated),
        objective_score=objective_score,
        solver_status=status,
        filtered_by_relevance_ids=filtered_by_relevance_ids,
        blocked_by_max_share_ids=blocked_by_max_share_ids,
        available_candidate_count=len(available),
        effective_minimum_creators=effective_minimum,
        selected_unsupported_ids=[cid for cid in selected_sorted if not supported_by_id[cid]],
    )
