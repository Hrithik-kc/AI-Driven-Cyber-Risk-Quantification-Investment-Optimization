"""
Optimization model definition (PuLP).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Builds the 0/1 Integer Linear Program to minimize modeled residual Expected Annual Loss (EAL):
    min  Residual EAL = Baseline EAL - sum(Delta_EAL_i * x_i)
    subject to:
        sum(c_i * x_i) <= Budget
        x_i in {0, 1}
        x_i = 1 for i in Mandatory
        x_i = 0 for i in Excluded
        x_child <= x_parent for dependencies
"""

from __future__ import annotations

try:
    import pulp
except ImportError:  # pragma: no cover
    pulp = None  # type: ignore[assignment]

from backend.app.engine.optimizer.constraints import (
    apply_budget_constraint,
    apply_dependency_constraints,
    apply_excluded_constraints,
    apply_mandatory_constraints,
)


def build_eal_optimization_model(
    baseline_eal: float,
    controls: list[dict[str, Any]],
    budget: float,
    mandatory_ids: set[str],
    excluded_ids: set[str],
    dependencies: dict[str, list[str]],
) -> tuple[
    pulp.LpProblem,
    dict[str, pulp.LpVariable],
    dict[str, float],
    dict[str, float],
]:
    """Build the PuLP model to minimize modeled residual EAL under constraints.

    Parameters
    ----------
    baseline_eal : float
        Current modeled Expected Annual Loss ($/year).
    controls : list[dict]
        Candidate controls, each containing at minimum 'id' and 'cost',
        and either 'effectiveness' (0.0-1.0) or 'eal_reduction'.
    budget : float
        Available expenditure limit ($).
    mandatory_ids : set[str]
        IDs of candidate controls that must be selected.
    excluded_ids : set[str]
        IDs of candidate controls that must NOT be selected.
    dependencies : dict[str, list[str]]
        Mapping of child_control_id -> list of parent_control_ids that are prerequisites.

    Returns
    -------
    (prob, control_vars, cost_map, eal_reduction_map)
    """
    if pulp is None:
        raise ImportError(
            "The 'pulp' package is required for investment optimization. "
            "Please run 'pip install PuLP' or activate your project virtual environment."
        )

    prob = pulp.LpProblem("Cyber_Risk_EAL_Optimization", pulp.LpMinimize)

    control_ids = [str(c["id"]) for c in controls]

    # Binary decision variables x_i in {0, 1}
    control_vars: dict[str, Any] = {}
    for cid in control_ids:
        var_name = f"Control_{cid}"
        if hasattr(prob, "add_variable"):
            # PuLP 3.0+ / 4.0+ (Rust core)
            control_vars[cid] = prob.add_variable(var_name, cat="Binary")
        elif hasattr(prob, "addVariable"):
            # PuLP 2.x with addVariable
            control_vars[cid] = prob.addVariable(pulp.LpVariable(var_name, cat=pulp.LpBinary))
        else:
            control_vars[cid] = pulp.LpVariable(var_name, cat=pulp.LpBinary)

    # Map costs and estimated EAL reductions
    cost_map: dict[str, float] = {}
    eal_reduction_map: dict[str, float] = {}

    for c in controls:
        cid = str(c["id"])
        cost_map[cid] = float(c.get("cost", 0.0))

        if "eal_reduction" in c and c["eal_reduction"] is not None:
            reduction = float(c["eal_reduction"])
        elif "effectiveness" in c and c["effectiveness"] is not None:
            reduction = float(c["effectiveness"]) * baseline_eal
        else:
            reduction = 0.0

        eal_reduction_map[cid] = reduction

    # Objective function: Minimize modeled residual EAL
    # residual EAL = baseline_eal - sum(Delta_EAL_i * x_i)
    prob += (
        baseline_eal
        - pulp.lpSum(eal_reduction_map[cid] * control_vars[cid] for cid in control_ids),
        "Minimize_Residual_EAL",
    )

    # 1. Budget constraint: sum(c_i * x_i) <= Budget
    apply_budget_constraint(prob, control_vars, cost_map, budget)

    # 2. Mandatory control constraints: x_i = 1
    apply_mandatory_constraints(prob, control_vars, mandatory_ids)

    # 3. Excluded control constraints: x_i = 0
    apply_excluded_constraints(prob, control_vars, excluded_ids)

    # 4. Dependency constraints: x_child <= x_parent
    apply_dependency_constraints(prob, control_vars, dependencies)

    return prob, control_vars, cost_map, eal_reduction_map
