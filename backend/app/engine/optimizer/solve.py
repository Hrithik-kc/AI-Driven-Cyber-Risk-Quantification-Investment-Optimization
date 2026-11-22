"""
Solve and report feasibility for budget-constrained control optimization.

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Per PRD v2.1:
- Minimizes modeled residual Expected Annual Loss (EAL) subject to budget and constraints.
- Output includes selected controls, total cost, remaining budget, baseline EAL,
  residual EAL, estimated EAL reduction, feasibility status, and the rationale
  for each recommendation.
- VaR and CVaR are compared before and after optimization where calculated.
- The system shall not return a portfolio that exceeds the configured budget.
- If the constraints cannot be satisfied, it reports infeasibility clearly.
"""

from __future__ import annotations

try:
    import pulp
except ImportError:  # pragma: no cover
    pulp = None  # type: ignore[assignment]

from backend.app.engine.optimizer.constraints import validate_constraint_feasibility
from backend.app.engine.optimizer.model import build_eal_optimization_model


def _solve_with_scipy(
    controls: list[dict[str, Any]],
    budget: float,
    cost_map: dict[str, float],
    eal_reduction_map: dict[str, float],
    mandatory_ids: set[str],
    excluded_ids: set[str],
    dep_map: dict[str, list[str]],
) -> dict[str, float] | None:
    """Fallback MILP solver using scipy.optimize.milp when external PuLP solver binaries are absent."""
    try:
        import numpy as np
        from scipy.optimize import milp, LinearConstraint, Bounds
    except ImportError:
        return None

    cids = [str(c["id"]) for c in controls]
    n = len(cids)
    if n == 0:
        return {}

    id_to_idx = {cid: i for i, cid in enumerate(cids)}

    # Objective: maximize reduction => minimize negative reduction
    c = np.array([-eal_reduction_map.get(cid, 0.0) for cid in cids], dtype=float)

    # 1. Budget constraint: sum(cost_i * x_i) <= budget
    A_rows = [[cost_map.get(cid, 0.0) for cid in cids]]
    b_l = [-np.inf]
    b_u = [float(budget)]

    # 2. Dependency constraints: x_child - x_parent <= 0
    for child, parents in dep_map.items():
        if child not in id_to_idx:
            continue
        c_idx = id_to_idx[child]
        for parent in parents:
            if parent not in id_to_idx:
                continue
            p_idx = id_to_idx[parent]
            dep_row = [0.0] * n
            dep_row[c_idx] = 1.0
            dep_row[p_idx] = -1.0
            A_rows.append(dep_row)
            b_l.append(-np.inf)
            b_u.append(0.0)

    # Variable bounds: x_i in [0, 1]
    lb = np.zeros(n, dtype=float)
    ub = np.ones(n, dtype=float)

    for cid in mandatory_ids:
        if cid in id_to_idx:
            lb[id_to_idx[cid]] = 1.0

    for cid in excluded_ids:
        if cid in id_to_idx:
            ub[id_to_idx[cid]] = 0.0

    constraints = LinearConstraint(np.array(A_rows), np.array(b_l), np.array(b_u))
    bounds = Bounds(lb, ub)
    integrality = np.ones(n)

    res = milp(c=c, constraints=constraints, bounds=bounds, integrality=integrality)
    if not res.success or res.x is None:
        return None

    return {cid: float(res.x[i]) for i, cid in enumerate(cids)}


def _get_var_value(var: Any) -> float:
    """Safely extract solved variable value across PuLP 2.x, 3.x, and 4.x."""
    if var is None:
        return 0.0
    val = getattr(var, "varValue", None)
    if val is not None:
        return float(val)
    if hasattr(var, "value"):
        v = var.value() if callable(var.value) else var.value
        if v is not None:
            return float(v)
    if pulp is not None:
        try:
            v = pulp.value(var)
            if v is not None:
                return float(v)
        except Exception:
            pass
    return 0.0


def _normalize_id_set(raw_ids: Any) -> set[str]:
    """Convert a collection or single ID into a set of string IDs."""
    if raw_ids is None:
        return set()
    if isinstance(raw_ids, (str, int)):
        return {str(raw_ids)}
    return {str(i) for i in raw_ids}


def _normalize_dependencies(
    raw_deps: Any,
    controls: list[dict[str, Any]],
) -> dict[str, list[str]]:
    """Parse dependencies from input arguments and control dicts."""
    dep_map: dict[str, list[str]] = {}

    # 1. Parse dependencies inside control dicts (e.g. control['dependencies'] = [1, 2])
    for c in controls:
        cid = str(c.get("id"))
        if "dependencies" in c and c["dependencies"]:
            deps = c["dependencies"]
            if isinstance(deps, (str, int)):
                dep_map.setdefault(cid, []).append(str(deps))
            else:
                dep_map.setdefault(cid, []).extend(str(d) for d in deps)

    # 2. Parse explicit dependencies argument
    if raw_deps:
        if isinstance(raw_deps, dict):
            for child, parents in raw_deps.items():
                child_id = str(child)
                if isinstance(parents, (str, int)):
                    dep_map.setdefault(child_id, []).append(str(parents))
                else:
                    dep_map.setdefault(child_id, []).extend(str(p) for p in parents)
        elif isinstance(raw_deps, list):
            for item in raw_deps:
                if isinstance(item, (tuple, list)) and len(item) == 2:
                    child_id, parent_id = str(item[0]), str(item[1])
                    dep_map.setdefault(child_id, []).append(parent_id)

    return dep_map


def optimize_control_portfolio(
    baseline_eal: float,
    controls: list[dict[str, Any]],
    budget: float,
    mandatory_controls: list[int | str] | set[str] | None = None,
    excluded_controls: list[int | str] | set[str] | None = None,
    dependencies: dict[str, list[str]] | list[tuple[str, str]] | None = None,
    baseline_var: float | None = None,
    baseline_cvar: float | None = None,
) -> dict[str, Any]:
    """Select the optimal set of security controls minimizing residual EAL
    within budget and configured control constraints.

    Parameters
    ----------
    baseline_eal : float
        Modeled baseline Expected Annual Loss ($/year).
    controls : list[dict]
        Candidate controls. Each dict must contain:
        - ``id``: unique identifier
        - ``name``: label
        - ``cost``: implementation cost ($)
        - ``effectiveness`` (0.0-1.0) or ``eal_reduction`` ($)
        - optional: ``rationale``, ``mandatory``, ``excluded``, ``dependencies``
    budget : float
        Available budget ceiling ($).
    mandatory_controls : list or set, optional
        IDs of controls that must be selected (x_i = 1).
    excluded_controls : list or set, optional
        IDs of controls that must be excluded (x_i = 0).
    dependencies : dict or list, optional
        Prerequisites where key depends on value(s).
    baseline_var : float, optional
        Pre-mitigation VaR-95% for tail-risk scenario comparison.
    baseline_cvar : float, optional
        Pre-mitigation CVaR-95% for tail-risk scenario comparison.

    Returns
    -------
    dict with:
        ``status``                  - "Optimal" | "Infeasible"
        ``is_feasible``             - True | False
        ``selected_controls``       - List of chosen control dicts with rationales
        ``total_cost``              - Sum of selected control costs ($)
        ``remaining_budget``        - Budget - total_cost ($)
        ``baseline_eal``            - Pre-mitigation EAL ($)
        ``residual_eal``            - Post-mitigation EAL ($)
        ``estimated_eal_reduction`` - Expected Annual Loss reduction ($)
        ``baseline_var``            - Baseline VaR (if provided)
        ``residual_var``            - Residual VaR (if provided)
        ``var_reduction``           - VaR reduction (if provided)
        ``baseline_cvar``           - Baseline CVaR (if provided)
        ``residual_cvar``           - Residual CVaR (if provided)
        ``cvar_reduction``          - CVaR reduction (if provided)
        ``rationale``               - Recommendation rationale summary
        ``infeasibility_reason``    - Clear explanation if constraints cannot be met
    """
    if baseline_eal < 0:
        raise ValueError(f"baseline_eal must be >= 0; got {baseline_eal}")

    # Gather mandatory and excluded IDs from both arguments and control dicts
    mandatory_ids = _normalize_id_set(mandatory_controls)
    excluded_ids = _normalize_id_set(excluded_controls)

    for c in controls:
        cid = str(c.get("id"))
        if c.get("mandatory") is True or c.get("required") is True:
            mandatory_ids.add(cid)
        if c.get("excluded") is True:
            excluded_ids.add(cid)

    dep_map = _normalize_dependencies(dependencies, controls)

    cost_map = {str(c["id"]): float(c.get("cost", 0.0)) for c in controls}
    eal_reduction_map = {
        str(c["id"]): float(c.get("eal_reduction", c.get("effectiveness", 0.0) * baseline_eal))
        for c in controls
    }

    # Helper for building empty/infeasible responses
    def _infeasible_response(reason: str) -> dict[str, Any]:
        return {
            "status": "Infeasible",
            "is_feasible": False,
            "selected_controls": [],
            "total_cost": 0.0,
            "remaining_budget": round(float(budget), 2) if budget >= 0 else 0.0,
            "baseline_eal": round(baseline_eal, 2),
            "residual_eal": round(baseline_eal, 2),
            "estimated_eal_reduction": 0.0,
            "baseline_var": round(baseline_var, 2) if baseline_var is not None else None,
            "residual_var": round(baseline_var, 2) if baseline_var is not None else None,
            "var_reduction": 0.0 if baseline_var is not None else None,
            "baseline_cvar": round(baseline_cvar, 2) if baseline_cvar is not None else None,
            "residual_cvar": round(baseline_cvar, 2) if baseline_cvar is not None else None,
            "cvar_reduction": 0.0 if baseline_cvar is not None else None,
            "rosi": 0.0,
            "net_benefit": 0.0,
            "rationale": "No feasible control portfolio could be selected under configured constraints.",
            "infeasibility_reason": reason,
        }

    # Pre-solve feasibility checks
    is_valid, validation_reason = validate_constraint_feasibility(
        cost_map=cost_map,
        budget=budget,
        mandatory_ids=mandatory_ids,
        excluded_ids=excluded_ids,
        dependencies=dep_map,
    )
    if not is_valid:
        return _infeasible_response(validation_reason or "Constraint conflict detected.")

    # Edge case: No candidate controls provided
    if not controls:
        return {
            "status": "Optimal",
            "is_feasible": True,
            "selected_controls": [],
            "total_cost": 0.0,
            "remaining_budget": round(float(budget), 2),
            "baseline_eal": round(baseline_eal, 2),
            "residual_eal": round(baseline_eal, 2),
            "estimated_eal_reduction": 0.0,
            "baseline_var": round(baseline_var, 2) if baseline_var is not None else None,
            "residual_var": round(baseline_var, 2) if baseline_var is not None else None,
            "var_reduction": 0.0 if baseline_var is not None else None,
            "baseline_cvar": round(baseline_cvar, 2) if baseline_cvar is not None else None,
            "residual_cvar": round(baseline_cvar, 2) if baseline_cvar is not None else None,
            "cvar_reduction": 0.0 if baseline_cvar is not None else None,
            "rationale": "No candidate controls were supplied for optimization.",
            "infeasibility_reason": None,
        }

    # Solve using CBC / HiGHS via PuLP if available, falling back to SciPy MILP
    var_values: dict[str, float] | None = None
    status_name = "Optimal"

    if pulp is not None:
        try:
            prob, control_vars, cost_map, eal_reduction_map = build_eal_optimization_model(
                baseline_eal=baseline_eal,
                controls=controls,
                budget=budget,
                mandatory_ids=mandatory_ids,
                excluded_ids=excluded_ids,
                dependencies=dep_map,
            )
            solve_res = None
            for candidate in [
                getattr(pulp, "HiGHS", None),
                getattr(pulp, "PULP_CBC_CMD", None),
                None,
            ]:
                try:
                    if candidate is not None:
                        solver = candidate(msg=False)
                        if hasattr(solver, "available") and not solver.available():
                            continue
                        solve_res = prob.solve(solver)
                    else:
                        solve_res = prob.solve()
                    if solve_res is not None:
                        break
                except Exception:
                    continue

            is_optimal = False
            if hasattr(solve_res, "status"):
                status_enum = solve_res.status
                status_name = getattr(status_enum, "name", str(status_enum))
                has_sol = getattr(solve_res, "has_solution", False)
                is_optimal = (status_name == "Optimal" or int(status_enum) == 1 or has_sol)
            elif isinstance(solve_res, int):
                status_name = pulp.LpStatus.get(solve_res, "Undefined") if hasattr(pulp, "LpStatus") else "Optimal"
                is_optimal = (status_name == "Optimal")
            elif prob is not None:
                prob_status = getattr(prob, "status", None)
                if prob_status is not None and hasattr(pulp, "LpStatus"):
                    status_name = pulp.LpStatus.get(prob_status, "Undefined")
                    is_optimal = (status_name == "Optimal")

            if is_optimal and control_vars:
                var_values = {cid: _get_var_value(control_vars[cid]) for cid in control_vars}
        except Exception:
            var_values = None

    # Fallback to SciPy MILP solver if PuLP did not produce an optimal solution
    if var_values is None:
        var_values = _solve_with_scipy(
            controls=controls,
            budget=budget,
            cost_map=cost_map,
            eal_reduction_map=eal_reduction_map,
            mandatory_ids=mandatory_ids,
            excluded_ids=excluded_ids,
            dep_map=dep_map,
        )

    if var_values is None:
        return _infeasible_response(
            f"Solver status '{status_name}': Constraints could not be satisfied within budget ₹{budget:,.2f}."
        )

    # Collect selected controls
    selected: list[dict[str, Any]] = []
    total_cost = 0.0
    total_reduction = 0.0

    # Determine which controls act as prerequisites for others
    required_as_dependency: set[str] = set()
    for child_id, parents in dep_map.items():
        if var_values.get(child_id, 0.0) >= 0.5:
            required_as_dependency.update(parents)

    for ctrl in controls:
        cid = str(ctrl["id"])
        if var_values.get(cid, 0.0) >= 0.5:
            # Build rationale for this selected control
            reasons: list[str] = []
            if cid in mandatory_ids:
                reasons.append("Mandatory control constraint")
            if cid in required_as_dependency:
                reasons.append("Required prerequisite dependency")

            cost = cost_map[cid]
            red = eal_reduction_map[cid]
            reasons.append(f"Reduces annual loss exposure by ₹{red:,.0f} at cost ₹{cost:,.0f}")

            ctrl_copy = dict(ctrl)
            ctrl_copy["rationale"] = "; ".join(reasons)
            selected.append(ctrl_copy)
            total_cost += cost
            total_reduction += red

    # Safety check: Spend must NEVER exceed budget
    if total_cost > budget + 1e-5:
        return _infeasible_response(
            f"Optimization portfolio cost ₹{total_cost:,.2f} exceeded budget ₹{budget:,.2f}."
        )

    # Cap estimated reduction at baseline EAL (cannot reduce loss below zero)
    capped_reduction = min(baseline_eal, total_reduction)
    residual_eal = max(0.0, baseline_eal - capped_reduction)
    remaining_budget = max(0.0, budget - total_cost)

    # Tail-risk metric comparison (VaR / CVaR)
    residual_ratio = (residual_eal / baseline_eal) if baseline_eal > 0 else 0.0
    residual_ratio = max(0.0, min(1.0, residual_ratio))

    res_var = round(baseline_var * residual_ratio, 2) if baseline_var is not None else None
    var_red = round(baseline_var - res_var, 2) if (baseline_var is not None and res_var is not None) else None

    res_cvar = round(baseline_cvar * residual_ratio, 2) if baseline_cvar is not None else None
    cvar_red = round(baseline_cvar - res_cvar, 2) if (baseline_cvar is not None and res_cvar is not None) else None

    # Overall recommendation rationale
    if selected:
        overall_rationale = (
            f"Recommended portfolio of {len(selected)} control(s) minimizes residual EAL to "
            f"₹{residual_eal:,.2f} (EAL reduction: ₹{capped_reduction:,.2f}) for total cost of "
            f"₹{total_cost:,.2f}, leaving ₹{remaining_budget:,.2f} remaining budget."
        )
    else:
        overall_rationale = (
            f"No candidate controls selected. Residual EAL remains at baseline ₹{residual_eal:,.2f}."
        )

    return {
        "status": "Optimal",
        "is_feasible": True,
        "selected_controls": selected,
        "total_cost": round(total_cost, 2),
        "remaining_budget": round(remaining_budget, 2),
        "baseline_eal": round(baseline_eal, 2),
        "residual_eal": round(residual_eal, 2),
        "estimated_eal_reduction": round(capped_reduction, 2),
        "baseline_var": round(baseline_var, 2) if baseline_var is not None else None,
        "residual_var": res_var,
        "var_reduction": var_red,
        "baseline_cvar": round(baseline_cvar, 2) if baseline_cvar is not None else None,
        "residual_cvar": res_cvar,
        "cvar_reduction": cvar_red,
        "rosi": round((capped_reduction - total_cost) / total_cost, 4) if total_cost > 0 else 0.0,
        "net_benefit": round(capped_reduction - total_cost, 2),
        "rationale": overall_rationale,
        "infeasibility_reason": None,
    }


def solve_investment_optimization(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Alias for optimize_control_portfolio."""
    return optimize_control_portfolio(*args, **kwargs)
