"""
Math Engine — Monte Carlo risk simulation & PuLP investment optimizer.

Pure calculation logic.  No FastAPI / SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from typing import Any

import numpy as np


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
    if iterations <= 0:
        raise ValueError(f"Iterations must be > 0; got {iterations}")

    if lef == 0.0:
        return {
            "eal": 0.0,
            "var_95": 0.0,
            "cvar_95": 0.0,
            "iterations": iterations,
            "annual_losses": np.zeros(iterations, dtype=float), # type: ignore
        }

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
        "annual_losses": annual_losses, # type: ignore
    }


def compute_loss_exceedance_curve(
    annual_losses: np.ndarray | list[float],
    num_points: int = 100,
) -> list[dict[str, float]]:
    """Compute the Loss Exceedance Curve (LEC) from simulated annual losses.

    Maps loss levels x to exceedance probability P(Loss >= x).
    Returns an array of dicts with keys "loss" and "exceedance_probability"
    ordered by loss ascending, with probability monotonically decreasing from 1.0 to ~0.0.

    Parameters
    ----------
    annual_losses : np.ndarray or list of float
        Simulated annual loss amounts.
    num_points : int, optional
        Target resolution of points on the curve (default 100).

    Returns
    -------
    list of dict with keys "loss" (float) and "exceedance_probability" (float).
    """
    losses = np.asarray(annual_losses, dtype=float)
    if len(losses) == 0:
        return []

    if np.all(losses <= 0.0):
        return [{"loss": 0.0, "exceedance_probability": 0.0}]

    raw_pcts = np.linspace(0.0, 99.5, max(10, num_points))
    pcts = np.sort(np.unique(np.concatenate([raw_pcts, [95.0, 99.9]])))

    loss_quantiles = np.percentile(losses, pcts)

    curve: list[dict[str, float]] = []
    seen_losses: set[float] = set()

    for pct, loss_val in zip(pcts, loss_quantiles):
        rounded_loss = round(float(loss_val), 2)
        exceed_prob = round(float(1.0 - (pct / 100.0)), 4)

        if rounded_loss == 0.0 and 0.0 in seen_losses:
            continue
        seen_losses.add(rounded_loss)

        curve.append({
            "loss": rounded_loss,
            "exceedance_probability": exceed_prob,
        })

    if not curve or curve[0]["loss"] > 0:
        curve.insert(0, {"loss": 0.0, "exceedance_probability": 1.0})

    return curve



# ---------------------------------------------------------------------------
# Module D: Budget‑Constrained Control Optimization (0/1 Knapsack)
# ---------------------------------------------------------------------------
# Module D: Budget-Constrained Control Optimization (Residual EAL Minimization)
# ---------------------------------------------------------------------------

try:
    from backend.app.engine.optimizer.solve import optimize_control_portfolio
except ModuleNotFoundError:
    try:
        from app.engine.optimizer.solve import optimize_control_portfolio
    except ModuleNotFoundError:
        from optimizer.solve import optimize_control_portfolio


def optimize_investments(
    baseline_eal: float | None = None,
    controls: list[dict[str, Any]] | None = None,
    budget: float = 0.0,
    *,
    baseline_cvar: float | None = None,
    baseline_var: float | None = None,
    mandatory_controls: list[int | str] | set[str] | None = None,
    excluded_controls: list[int | str] | set[str] | None = None,
    dependencies: dict[str, list[str]] | list[tuple[str, str]] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Select the optimal set of security controls that minimizes modeled
    residual Expected Annual Loss (EAL) within budget and configured constraints.

    Parameters
    ----------
    baseline_eal : float, optional
        Current baseline Expected Annual Loss ($). If omitted and ``baseline_cvar``
        is provided, ``baseline_cvar`` is used as a fallback for compatibility.
    controls : list[dict]
        Candidate controls. Each dict must contain:
        - ``id``            - unique identifier (str or int)
        - ``name``          - human-readable label
        - ``cost``          - implementation cost ($)
        - ``effectiveness`` - fractional risk reduction (0.0-1.0) or ``eal_reduction``
    budget : float
        Maximum total spend ($).
    baseline_cvar : float, optional
        Current (pre-mitigation) CVaR-95% for tail-risk comparison.
    baseline_var : float, optional
        Current (pre-mitigation) VaR-95% for tail-risk comparison.
    mandatory_controls : list or set, optional
        IDs of controls that must be selected (x_i = 1).
    excluded_controls : list or set, optional
        IDs of controls that must not be selected (x_i = 0).
    dependencies : dict or list, optional
        Dependency relationships where child control requires parent control.

    Returns
    -------
    dict with keys:
        ``status``                  - solver feasibility status ("Optimal", "Infeasible")
        ``is_feasible``             - True if all constraints satisfied within budget
        ``selected_controls``       - list of chosen control dicts with rationales
        ``total_cost``              - sum of selected control costs ($)
        ``remaining_budget``        - unallocated budget ($)
        ``baseline_eal``            - pre-mitigation EAL ($)
        ``residual_eal``            - post-mitigation EAL ($)
        ``estimated_eal_reduction`` - EAL reduction achieved ($)
        ``baseline_var``            - pre-mitigation VaR ($)
        ``residual_var``            - post-mitigation VaR ($)
        ``var_reduction``           - reduction in VaR ($)
        ``baseline_cvar``           - pre-mitigation CVaR ($)
        ``residual_cvar``           - post-mitigation CVaR ($)
        ``cvar_reduction``          - reduction in CVaR ($)
        ``rationale``               - recommendation rationale summary
        ``infeasibility_reason``    - reason if constraints cannot be satisfied
        ``risk_reduction``          - alias to estimated_eal_reduction
        ``rosi``                    - Return on Security Investment
    """
    # Backward-compatibility fallback if baseline_cvar was passed positionally or as primary metric
    if baseline_eal is None:
        if baseline_cvar is not None:
            baseline_eal = baseline_cvar
        elif "baseline" in kwargs:
            baseline_eal = float(kwargs["baseline"])
        else:
            baseline_eal = 0.0

    if controls is None:
        controls = []

    res = optimize_control_portfolio(
        baseline_eal=float(baseline_eal),
        controls=controls,
        budget=float(budget),
        mandatory_controls=mandatory_controls,
        excluded_controls=excluded_controls,
        dependencies=dependencies,
        baseline_var=baseline_var,
        baseline_cvar=baseline_cvar,
    )

    total_cost = res["total_cost"]
    eal_red = res["estimated_eal_reduction"]

    # ROSI = (Loss Reduction - Cost) / Cost
    if total_cost > 0:
        rosi = round((eal_red - total_cost) / total_cost, 4)
    else:
        rosi = 0.0

    res["risk_reduction"] = eal_red
    res["rosi"] = rosi

    return res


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
    print("  Investment Optimizer (EAL Minimization)")
    print("=" * 60)

    sample_controls = [
        {"id": 1, "name": "WAF",                    "cost": 15_000, "effectiveness": 0.30},
        {"id": 2, "name": "EDR",                     "cost": 25_000, "effectiveness": 0.25},
        {"id": 3, "name": "MFA Rollout",             "cost": 10_000, "effectiveness": 0.20},
        {"id": 4, "name": "Patch Management",        "cost":  8_000, "effectiveness": 0.15},
        {"id": 5, "name": "Security Awareness Training", "cost": 5_000, "effectiveness": 0.10},
    ]

    opt_result = optimize_investments(
        baseline_eal=mc_result["eal"],
        controls=sample_controls,
        budget=40_000,
        baseline_var=mc_result["var_95"],
        baseline_cvar=mc_result["cvar_95"],
    )

    print(f"  Status          : {opt_result['status']}")
    print(f"  Is Feasible     : {opt_result['is_feasible']}")
    print(f"  Budget          : $40,000")
    print(f"  Baseline EAL    : ${opt_result['baseline_eal']:,.2f}")
    print(f"  Residual EAL    : ${opt_result['residual_eal']:,.2f}")
    print(f"  EAL Reduction   : ${opt_result['estimated_eal_reduction']:,.2f}")
    print(f"  Total Cost      : ${opt_result['total_cost']:,.2f}")
    print(f"  Remaining Budget: ${opt_result['remaining_budget']:,.2f}")
    if opt_result.get("residual_cvar") is not None:
        print(f"  Baseline CVaR   : ${opt_result['baseline_cvar']:,.2f}")
        print(f"  Residual CVaR   : ${opt_result['residual_cvar']:,.2f}")
    print(f"  Selected Controls:")
    for c in opt_result["selected_controls"]:
        print(f"    - {c['name']} (${c['cost']:,}, eff={c.get('effectiveness', 0):.0%}) -> {c.get('rationale')}")

