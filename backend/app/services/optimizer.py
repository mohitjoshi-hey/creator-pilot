"""PuLP campaign optimisation."""

from __future__ import annotations

from dataclasses import dataclass

import pulp


@dataclass
class OptimizerCandidate:
    creator_id: str
    price_inr: float
    predicted_views: float
    priority_weight: float
    mandatory: bool = False
    excluded: bool = False
    spend_cap_inr: float | None = None


@dataclass
class OptimizerResult:
    selected_ids: list[str]
    blocked_ids: list[str]
    allocations_inr: dict[str, float]
    total_allocated_inr: float
    remaining_inr: float
    objective_score: float
    solver_status: str


def solve_campaign(candidates: list[OptimizerCandidate], budget_inr: float) -> OptimizerResult:
    if budget_inr <= 0:
        raise ValueError("Campaign budget must be greater than zero.")
    if not candidates:
        raise ValueError("No creator candidates available for optimisation.")

    mandatory_ids = [c.creator_id for c in candidates if c.mandatory]
    excluded_ids = [c.creator_id for c in candidates if c.excluded]
    overlap = sorted(set(mandatory_ids).intersection(excluded_ids))
    if overlap:
        raise ValueError(f"Creator cannot be both mandatory and excluded: {', '.join(overlap)}")

    blocked_ids = [
        c.creator_id
        for c in candidates
        if c.spend_cap_inr is not None and c.price_inr > c.spend_cap_inr + 1e-9
    ]
    mandatory_blocked = sorted(set(mandatory_ids).intersection(blocked_ids))
    if mandatory_blocked:
        raise ValueError(
            "Mandatory creator blocked by auditor conflict spend cap: "
            f"{', '.join(mandatory_blocked)}. Verify before paying or remove mandatory inclusion."
        )

    mandatory_cost = sum(c.price_inr for c in candidates if c.mandatory)
    if mandatory_cost > budget_inr + 1e-9:
        raise ValueError(
            f"Mandatory creators cost ₹{mandatory_cost:,.0f}, exceeding budget ₹{budget_inr:,.0f}."
        )

    problem = pulp.LpProblem("creator_pilot_campaign", pulp.LpMaximize)
    x = {
        c.creator_id: problem.add_variable(f"select_{c.creator_id.replace('-', '_')}", cat="Binary")
        for c in candidates
    }
    problem.setObjective(
        pulp.lpSum(c.predicted_views * c.priority_weight * x[c.creator_id] for c in candidates)
    )
    problem.addConstraint(
        pulp.lpSum(c.price_inr * x[c.creator_id] for c in candidates) <= budget_inr,
        name="budget",
    )

    for c in candidates:
        if c.mandatory:
            problem.addConstraint(x[c.creator_id] == 1, name=f"mandatory_{c.creator_id}")
        if c.excluded or c.creator_id in blocked_ids:
            problem.addConstraint(x[c.creator_id] == 0, name=f"excluded_{c.creator_id}")
        if c.spend_cap_inr is not None:
            problem.addConstraint(
                c.price_inr * x[c.creator_id] <= c.spend_cap_inr,
                name=f"cap_{c.creator_id}",
            )

    solver = pulp.getSolver("HiGHS", msg=False)
    result = problem.solve(solver)
    status = str(getattr(result, "status_str", "")) or str(getattr(result, "status", ""))
    if status != "Optimal":
        raise ValueError(f"Optimisation could not find an optimal plan (status: {status}).")

    selected_ids = [
        c.creator_id
        for c in candidates
        if x[c.creator_id].value() is not None and x[c.creator_id].value() > 0.5
    ]
    price_by_id = {c.creator_id: c.price_inr for c in candidates}
    score_by_id = {c.creator_id: c.predicted_views * c.priority_weight for c in candidates}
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
    )
