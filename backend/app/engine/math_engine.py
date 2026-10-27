"""
Math Engine — Monte Carlo risk simulation & PuLP investment optimizer.

Pure calculation logic.  No FastAPI / SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pulp


# ---------------------------------------------------------------------------
# Module C: Monte Carlo Risk Simulation
# ---------------------------------------------------------------------------

def run_monte_carlo(
    lef: float,
    lm_mean: float,
    lm_std: float,
    iterations: int = 10_000,
    seed: int | None = None,
) -> dict[str, float]:
    """Simulate annual cyber losses and return EAL, VaR‑95 %, and CVaR‑95 %.

    Parameters
    ----------
    lef : float
        Loss Event Frequency — probability of at least one loss event per
        year (0.0–1.0).  Used as *p* in a Bernoulli (binomial n=1) draw.
    lm_mean : float
        Mean of the loss‑magnitude distribution (dollars).  Mapped to the
        underlying normal *μ* = ln(lm_mean) for ``np.random.lognormal``.
    lm_std : float
        Standard deviation (sigma) of the underlying normal distribution
        used by ``np.random.lognormal``.  Controls the spread / skew of
        individual loss amounts.
    iterations : int, optional
        Number of Monte Carlo iterations (default 10 000).
    seed : int | None, optional
        RNG seed for reproducibility.  ``None`` → non‑deterministic.

    Returns
    -------
    dict with keys ``eal``, ``var_95``, ``cvar_95``, ``iterations``,
    and the raw ``annual_losses`` array (for downstream use such as
    plotting the loss‑exceedance curve).
    """
    if not 0.0 <= lef <= 1.0:
        raise ValueError(f"LEF must be in [0, 1]; got {lef}")
    if lm_mean <= 0:
        raise ValueError(f"LM mean must be > 0; got {lm_mean}")
    if lm_std < 0:
        raise ValueError(f"LM std must be >= 0; got {lm_std}")

    rng = np.random.default_rng(seed)

    # Step 1: Did a loss event occur this year? (Bernoulli per iteration)
    events: np.ndarray = rng.binomial(n=1, p=lef, size=iterations)

    # Step 2: If an event occurs, how large is the loss?
    losses: np.ndarray = rng.lognormal(
        mean=np.log(lm_mean), sigma=lm_std, size=iterations
    )

    # Step 3: Annual loss = event indicator × loss magnitude
    annual_losses: np.ndarray = events * losses

    # --- Risk metrics ---
    eal: float = float(np.mean(annual_losses))
    var_95: float = float(np.percentile(annual_losses, 95))

    # CVaR (Conditional VaR) = expected loss given that loss >= VaR
    tail = annual_losses[annual_losses >= var_95]
    cvar_95: float = float(np.mean(tail)) if len(tail) > 0 else var_95

    return {
        "eal": round(eal, 2),
        "var_95": round(var_95, 2),
        "cvar_95": round(cvar_95, 2),
        "iterations": iterations,
        "annual_losses": annual_losses,
    }


# ---------------------------------------------------------------------------
# Module D: Budget‑Constrained Control Optimization (0/1 Knapsack)
# ---------------------------------------------------------------------------

def optimize_investments(
    baseline_cvar: float,
    controls: list[dict[str, Any]],
    budget: float,
) -> dict[str, Any]:
    """Select the optimal set of security controls that minimises residual
    CVaR within a strict budget constraint using 0/1 Linear Programming.

    Parameters
    ----------
    baseline_cvar : float
        Current (pre‑mitigation) CVaR‑95 % in dollars.
    controls : list[dict]
        Each dict must contain:
        - ``id``            – unique identifier (str or int)
        - ``name``          – human‑readable label
        - ``cost``          – implementation cost ($)
        - ``effectiveness`` – fractional risk reduction (0.0–1.0)
    budget : float
        Maximum total spend ($).

    Returns
    -------
    dict with keys:
        ``status``           – solver status (e.g. "Optimal")
        ``selected_controls``– list of chosen control dicts
        ``total_cost``       – sum of selected control costs
        ``residual_cvar``    – CVaR after applying selected controls
        ``risk_reduction``   – dollars of CVaR removed
        ``rosi``             – Return on Security Investment
    """
    if baseline_cvar < 0:
        raise ValueError(f"baseline_cvar must be >= 0; got {baseline_cvar}")
    if budget < 0:
        raise ValueError(f"budget must be >= 0; got {budget}")

    # --- Build the LP model ---
    prob = pulp.LpProblem("Cyber_Investment", pulp.LpMinimize)

    # Binary decision variable for each control: 1 = selected, 0 = not
    control_ids = [str(c["id"]) for c in controls]
    control_vars = {
        cid: prob.add_variable(name=f"Control_{cid}", cat="Binary")
        for cid in control_ids
    }

    # Look‑up maps keyed by control id (as string)
    cost_map = {str(c["id"]): c["cost"] for c in controls}
    eff_map = {str(c["id"]): c["effectiveness"] for c in controls}

    # Objective: minimise residual CVaR
    #   residual = baseline_cvar − Σ (effectiveness_i × baseline_cvar × x_i)
    prob += (
        baseline_cvar
        - pulp.lpSum(
            eff_map[cid] * baseline_cvar * control_vars[cid] for cid in control_ids
        ),
        "Minimise_Residual_CVaR",
    )

    # Budget constraint: Σ (cost_i × x_i) <= budget
    prob += (
        pulp.lpSum(cost_map[cid] * control_vars[cid] for cid in control_ids)
        <= budget,
        "Budget_Constraint",
    )

    # --- Solve (suppress console output) ---
    solver = pulp.getSolver("HiGHS", msg=False)
    solve_stats = prob.solve(solver)

    status = solve_stats.status.name  # e.g. "Optimal", "Infeasible"

    # --- Collect results ---
    selected: list[dict[str, Any]] = []
    total_cost = 0.0
    total_effectiveness = 0.0

    for ctrl in controls:
        cid = str(ctrl["id"])
        if control_vars[cid].varValue == 1:
            selected.append(ctrl)
            total_cost += ctrl["cost"]
            total_effectiveness += ctrl["effectiveness"]

    # Cap combined effectiveness at 1.0 (cannot reduce risk below zero)
    total_effectiveness = min(total_effectiveness, 1.0)

    risk_reduction = baseline_cvar * total_effectiveness
    residual_cvar = baseline_cvar - risk_reduction

    # ROSI = (Risk Reduction − Cost) / Cost
    if total_cost > 0:
        rosi = (risk_reduction - total_cost) / total_cost
    else:
        rosi = 0.0  # No spend → no return metric

    return {
        "status": status,
        "selected_controls": selected,
        "total_cost": round(total_cost, 2),
        "residual_cvar": round(residual_cvar, 2),
        "risk_reduction": round(risk_reduction, 2),
        "rosi": round(rosi, 4),
    }


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  Monte Carlo Risk Simulation")
    print("=" * 60)

    mc_result = run_monte_carlo(
        lef=0.3,          # 30 % chance of a loss event per year
        lm_mean=500_000,  # average loss magnitude $500k
        lm_std=0.5,       # lognormal sigma
        iterations=10_000,
        seed=42,
    )

    print(f"  Iterations : {mc_result['iterations']:,}")
    print(f"  EAL        : ${mc_result['eal']:,.2f}")
    print(f"  VaR 95%    : ${mc_result['var_95']:,.2f}")
    print(f"  CVaR 95%   : ${mc_result['cvar_95']:,.2f}")

    print()
    print("=" * 60)
    print("  Investment Optimizer (0/1 Knapsack)")
    print("=" * 60)

    sample_controls = [
        {"id": 1, "name": "WAF",                    "cost": 15_000, "effectiveness": 0.30},
        {"id": 2, "name": "EDR",                     "cost": 25_000, "effectiveness": 0.25},
        {"id": 3, "name": "MFA Rollout",             "cost": 10_000, "effectiveness": 0.20},
        {"id": 4, "name": "Patch Management",        "cost":  8_000, "effectiveness": 0.15},
        {"id": 5, "name": "Security Awareness Training", "cost": 5_000, "effectiveness": 0.10},
    ]

    opt_result = optimize_investments(
        baseline_cvar=mc_result["cvar_95"],
        controls=sample_controls,
        budget=40_000,
    )

    print(f"  Status          : {opt_result['status']}")
    print(f"  Budget          : $40,000")
    print(f"  Baseline CVaR   : ${mc_result['cvar_95']:,.2f}")
    print(f"  Residual CVaR   : ${opt_result['residual_cvar']:,.2f}")
    print(f"  Risk Reduction  : ${opt_result['risk_reduction']:,.2f}")
    print(f"  Total Cost      : ${opt_result['total_cost']:,.2f}")
    print(f"  ROSI            : {opt_result['rosi']:.2%}")
    print(f"  Selected Controls:")
    for c in opt_result["selected_controls"]:
        print(f"    - {c['name']} (${c['cost']:,}, eff={c['effectiveness']:.0%})")
