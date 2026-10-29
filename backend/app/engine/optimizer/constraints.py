"""
Optimizer constraints module (PuLP).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Enforces:
1. Budget constraint: sum(cost_i * x_i) <= budget
2. Mandatory control constraint: x_i = 1 for all required controls
3. Excluded control constraint: x_i = 0 for all excluded controls
4. Dependency constraints: x_child <= x_parent (child requires parent)
"""

from __future__ import annotations

try:
    import pulp
except ImportError:  # pragma: no cover
    pulp = None  # type: ignore[assignment]


def validate_constraint_feasibility(
    cost_map: dict[str, float],
    budget: float,
    mandatory_ids: set[str],
    excluded_ids: set[str],
    dependencies: dict[str, list[str]],
) -> tuple[bool, str | None]:
    """Pre-check obvious constraint contradictions before invoking the LP solver.

    Returns
    -------
    (is_feasible, reason_if_infeasible)
    """
    if budget < 0:
        return False, f"Configured budget cannot be negative (got {budget})."

    # 1. Conflict between mandatory and excluded
    conflict = mandatory_ids.intersection(excluded_ids)
    if conflict:
        return (
            False,
            f"Conflict: Control(s) {sorted(list(conflict))} are configured as both mandatory and excluded.",
        )

    # 2. Total cost of mandatory controls exceeds budget
    mandatory_cost = sum(cost_map.get(cid, 0.0) for cid in mandatory_ids)
    if mandatory_cost > budget:
        return (
            False,
            f"Budget exceeded by mandatory controls: Required controls cost ${mandatory_cost:,.2f}, "
            f"which exceeds the configured budget of ${budget:,.2f}.",
        )

    # 3. Mandatory control depends on an excluded control
    for child_id in mandatory_ids:
        parents = dependencies.get(child_id, [])
        for parent_id in parents:
            if parent_id in excluded_ids:
                return (
                    False,
                    f"Dependency violation: Mandatory control '{child_id}' depends on excluded control '{parent_id}'.",
                )

    return True, None


def apply_budget_constraint(
    prob: pulp.LpProblem,
    control_vars: dict[str, pulp.LpVariable],
    cost_map: dict[str, float],
    budget: float,
) -> None:
    """Add sum(cost_i * x_i) <= budget to the LP problem."""
    prob += (
        pulp.lpSum(cost_map[cid] * control_vars[cid] for cid in control_vars) <= budget,
        "Budget_Constraint",
    )


def apply_mandatory_constraints(
    prob: pulp.LpProblem,
    control_vars: dict[str, pulp.LpVariable],
    mandatory_ids: set[str],
) -> None:
    """Add x_i == 1 for all mandatory controls."""
    for cid in mandatory_ids:
        if cid in control_vars:
            prob += (
                control_vars[cid] == 1,
                f"Mandatory_Control_{cid}",
            )


def apply_excluded_constraints(
    prob: pulp.LpProblem,
    control_vars: dict[str, pulp.LpVariable],
    excluded_ids: set[str],
) -> None:
    """Add x_i == 0 for all excluded controls."""
    for cid in excluded_ids:
        if cid in control_vars:
            prob += (
                control_vars[cid] == 0,
                f"Excluded_Control_{cid}",
            )


def apply_dependency_constraints(
    prob: pulp.LpProblem,
    control_vars: dict[str, pulp.LpVariable],
    dependencies: dict[str, list[str]],
) -> None:
    """Add x_child <= x_parent for all dependency relationships.

    Control 'child' can only be selected (x_child = 1) if 'parent' is also
    selected (x_parent = 1).
    """
    for child_id, parents in dependencies.items():
        if child_id not in control_vars:
            continue
        for parent_id in parents:
            if parent_id in control_vars:
                prob += (
                    control_vars[child_id] <= control_vars[parent_id],
                    f"Dependency_{child_id}_requires_{parent_id}",
                )
