"""PuLP campaign optimisation with relevance filtering and budget-share constraints."""

from __future__ import annotations

from dataclasses import dataclass, field

import pulp

from app.core.formatting import format_inr

SUPPORTED_SPEND_SHARE_TARGET = 0.7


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
    supported_spend_share: float = 0.0
    supported_spend_target: float = SUPPORTED_SPEND_SHARE_TARGET
    supported_spend_rule_met: bool = True


def _build_problem(
    available: list[OptimizerCandidate],
    budget_inr: float,
    effective_minimum: int,
    supported: list[OptimizerCandidate],
    unsupported: list[OptimizerCandidate],
    sense: int,
    *,
    target_share: float | None = None,
) -> tuple[pulp.LpProblem, dict[str, pulp.LpVariable]]:
    problem = pulp.LpProblem("creator_pilot_campaign", sense)
    variables = {
        c.creator_id: problem.add_variable(f"select_{c.creator_id.replace('-', '_')}", cat="Binary")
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
            problem.addConstraint(variables[c.creator_id] == 1, name=f"mandatory_{c.creator_id}")
        if c.spend_cap_inr is not None:
            problem.addConstraint(
                c.price_inr * variables[c.creator_id] <= c.spend_cap_inr,
                name=f"cap_{c.creator_id}",
            )
    if target_share is not None and unsupported:
        supported_spend = pulp.lpSum(c.price_inr * variables[c.creator_id] for c in supported)
        total_spend = pulp.lpSum(c.price_inr * variables[c.creator_id] for c in available)
        problem.addConstraint(
            supported_spend - target_share * total_spend >= 0,
            name="supported_spend_share",
        )
    return problem, variables


def _primary_objective(
    available: list[OptimizerCandidate], variables: dict[str, pulp.LpVariable]
) -> pulp.LpAffineExpression:
    return pulp.lpSum(
        c.predicted_views * c.priority_weight * variables[c.creator_id] for c in available
    )


def _solve_problem(problem: pulp.LpProblem) -> str:
    solver = pulp.getSolver("HiGHS", msg=False)
    solver_result = problem.solve(solver)
    return str(getattr(solver_result, "status_str", "")) or str(
        getattr(solver_result, "status", "")
    )


def _selection_from(
    available: list[OptimizerCandidate], variables: dict[str, pulp.LpVariable]
) -> list[OptimizerCandidate]:
    return [
        c
        for c in available
        if variables[c.creator_id].value() is not None and variables[c.creator_id].value() > 0.5
    ]


def _spend_share(selection: list[OptimizerCandidate]) -> float:
    total = sum(c.price_inr for c in selection)
    if total <= 1e-9:
        return 0.0
    supported_spend = sum(c.price_inr for c in selection if c.supported_by_metadata)
    return supported_spend / total


def _solve_selection(
    available: list[OptimizerCandidate],
    budget_inr: float,
    effective_minimum: int,
    supported: list[OptimizerCandidate],
    unsupported: list[OptimizerCandidate],
    affordable_exists: bool,
) -> tuple[list[OptimizerCandidate] | None, str]:
    selection: list[OptimizerCandidate] | None = None
    result_status = ""
    if not unsupported:
        problem, x = _build_problem(
            available, budget_inr, effective_minimum, supported, unsupported, pulp.LpMaximize
        )
        problem.setObjective(_primary_objective(available, x))
        result_status = _solve_problem(problem)
        if result_status != "Optimal":
            raise ValueError(
                f"Optimisation could not find an optimal plan (status: {result_status})."
            )
        selection = _selection_from(available, x)
    else:
        problem, x = _build_problem(
            available,
            budget_inr,
            effective_minimum,
            supported,
            unsupported,
            pulp.LpMaximize,
            target_share=SUPPORTED_SPEND_SHARE_TARGET,
        )
        problem.setObjective(_primary_objective(available, x))
        target_status = _solve_problem(problem)
        if target_status == "Optimal":
            candidate = _selection_from(available, x)
            total = sum(c.price_inr for c in candidate)
            share = _spend_share(candidate)
            if total <= 1e-9:
                if not affordable_exists:
                    selection = candidate
                    result_status = target_status
            elif share + 1e-9 >= SUPPORTED_SPEND_SHARE_TARGET:
                selection = candidate
                result_status = target_status
        elif target_status != "Infeasible":
            raise ValueError(
                f"Optimisation could not find an optimal plan (status: {target_status})."
            )

        if selection is None:
            # The 70% target is unattainable: maximise the supported-spend share
            # with Dinkelbach iterations, then optimise value at that maximum share.
            base_problem, base_x = _build_problem(
                available, budget_inr, effective_minimum, supported, unsupported, pulp.LpMaximize
            )
            base_problem.setObjective(_primary_objective(available, base_x))
            base_status = _solve_problem(base_problem)
            if base_status != "Optimal":
                raise ValueError(
                    f"Optimisation could not find an optimal plan (status: {base_status})."
                )
            current_share = _spend_share(_selection_from(available, base_x))
            for _ in range(25):
                share_problem, share_x = _build_problem(
                    available,
                    budget_inr,
                    effective_minimum,
                    supported,
                    unsupported,
                    pulp.LpMaximize,
                )
                share_problem.setObjective(
                    pulp.lpSum(
                        c.price_inr
                        * ((1.0 if c.supported_by_metadata else 0.0) - current_share)
                        * share_x[c.creator_id]
                        for c in available
                    )
                )
                share_status = _solve_problem(share_problem)
                if share_status != "Optimal":
                    raise ValueError(
                        f"Optimisation could not find an optimal plan (status: {share_status})."
                    )
                candidate = _selection_from(available, share_x)
                objective_value = sum(
                    c.price_inr * ((1.0 if c.supported_by_metadata else 0.0) - current_share)
                    for c in candidate
                )
                candidate_share = _spend_share(candidate)
                if objective_value <= 1e-6 or candidate_share <= current_share + 1e-9:
                    break
                current_share = candidate_share
            fallback_target = max(0.0, current_share - 1e-6)
            final_problem, final_x = _build_problem(
                available,
                budget_inr,
                effective_minimum,
                supported,
                unsupported,
                pulp.LpMaximize,
                target_share=fallback_target,
            )
            final_problem.setObjective(_primary_objective(available, final_x))
            result_status = _solve_problem(final_problem)
            if result_status != "Optimal":
                raise ValueError(
                    f"Optimisation could not find an optimal plan (status: {result_status})."
                )
            selection = _selection_from(available, final_x)
    return selection, result_status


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
    supported = [c for c in available if c.supported_by_metadata]
    unsupported = [c for c in available if not c.supported_by_metadata]
    affordable_exists = affordable_count > 0

    selection, result_status = _solve_selection(
        available,
        budget_inr,
        effective_minimum,
        supported,
        unsupported,
        affordable_exists,
    )

    selected_ids = [c.creator_id for c in selection]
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
    final_share = _spend_share(selection)
    rule_met = total_allocated <= 1e-9 or (final_share + 1e-9 >= SUPPORTED_SPEND_SHARE_TARGET)
    return OptimizerResult(
        selected_ids=selected_sorted,
        blocked_ids=blocked_ids,
        allocations_inr={cid: price_by_id[cid] for cid in selected_sorted},
        total_allocated_inr=total_allocated,
        remaining_inr=max(0.0, budget_inr - total_allocated),
        objective_score=objective_score,
        solver_status=result_status,
        filtered_by_relevance_ids=filtered_by_relevance_ids,
        blocked_by_max_share_ids=blocked_by_max_share_ids,
        available_candidate_count=len(available),
        effective_minimum_creators=effective_minimum,
        selected_unsupported_ids=[cid for cid in selected_sorted if not supported_by_id[cid]],
        supported_spend_share=final_share,
        supported_spend_target=SUPPORTED_SPEND_SHARE_TARGET,
        supported_spend_rule_met=rule_met,
    )
