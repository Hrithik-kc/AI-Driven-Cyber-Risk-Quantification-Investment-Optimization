"""Pure Scenario Simulation Engine (FR-12).

Calculates baseline vs. scenario risk metrics (EAL, VaR-95%, CVaR-95%, ROSI)
by applying control selections, parameter overrides, and budget constraints
without modifying underlying model configuration. Pure math: no DB/FastAPI.
"""

from __future__ import annotations

from typing import Any
from backend.app.engine.math_engine import run_monte_carlo
from backend.app.engine.roi import calculate_rosi


def evaluate_scenario_risk(
    baseline_lef: float,
    baseline_lm_mean: float,
    baseline_lm_std: float,
    selected_controls: list[dict[str, Any]],
    parameter_overrides: dict[str, Any] | None = None,
    budget: float | None = None,
    iterations: int = 10_000,
    seed: int = 42,
) -> dict[str, Any]:
    """Simulate scenario risk deltas from control selections and parameter overrides.

    Controls can mitigate frequency, severity, or both.
    """
    overrides = parameter_overrides or {}

    # 1. Baseline Monte Carlo simulation
    baseline_sim = run_monte_carlo(
        lef=baseline_lef,
        lm_mean=baseline_lm_mean,
        lm_std=baseline_lm_std,
        iterations=iterations,
        seed=seed,
    )

    # 2. Apply external threat multipliers if provided
    freq_mult = float(overrides.get("frequency_multiplier", 1.0))
    sev_mult = float(overrides.get("severity_multiplier", 1.0))

    adj_lef = min(0.99, max(0.001, baseline_lef * freq_mult))
    adj_lm_mean = max(100.0, baseline_lm_mean * sev_mult)

    # Allow direct override if provided
    if "custom_lef" in overrides and overrides["custom_lef"] is not None:
        adj_lef = min(0.99, max(0.001, float(overrides["custom_lef"])))
    if "custom_lm_mean" in overrides and overrides["custom_lm_mean"] is not None:
        adj_lm_mean = max(100.0, float(overrides["custom_lm_mean"]))

    # 3. Apply control mitigations
    # Controls reduce frequency, severity, or general risk multiplicatively
    total_spend = 0.0
    freq_remaining = 1.0
    sev_remaining = 1.0

    for c in selected_controls:
        eff = max(0.0, min(0.99, float(c.get("effectiveness", 0.0))))
        cost = max(0.0, float(c.get("cost", 0.0)))
        total_spend += cost

        target_param = str(c.get("target_parameter", "frequency")).lower()
        if target_param in ("frequency", "lef"):
            freq_remaining *= (1.0 - eff)
        elif target_param in ("severity", "loss_magnitude", "lm"):
            sev_remaining *= (1.0 - eff)
        else:
            # Default affects frequency
            freq_remaining *= (1.0 - eff)

    scenario_lef = min(0.99, max(0.001, adj_lef * freq_remaining))
    scenario_lm_mean = max(100.0, adj_lm_mean * sev_remaining)

    # 4. Scenario Monte Carlo simulation
    scenario_sim = run_monte_carlo(
        lef=scenario_lef,
        lm_mean=scenario_lm_mean,
        lm_std=baseline_lm_std,
        iterations=iterations,
        seed=seed + 1,
    )

    # 5. Calculate Deltas and Reductions
    delta_eal = baseline_sim["eal"] - scenario_sim["eal"]
    delta_var = baseline_sim["var_95"] - scenario_sim["var_95"]
    delta_cvar = baseline_sim["cvar_95"] - scenario_sim["cvar_95"]

    pct_eal_reduction = (delta_eal / baseline_sim["eal"] * 100.0) if baseline_sim["eal"] > 0 else 0.0
    pct_var_reduction = (delta_var / baseline_sim["var_95"] * 100.0) if baseline_sim["var_95"] > 0 else 0.0

    # 6. ROSI and Budget calculations
    rosi_res = calculate_rosi(
        estimated_eal_reduction=max(0.0, delta_eal),
        annualized_control_cost=total_spend,
    )

    budget_status = "unconstrained"
    remaining_budget = None
    if budget is not None:
        remaining_budget = round(budget - total_spend, 2)
        budget_status = "within_budget" if remaining_budget >= 0 else "exceeded_budget"

    return {
        "baseline_metrics": {
            "lef": baseline_lef,
            "lm_mean": baseline_lm_mean,
            "lm_std": baseline_lm_std,
            "eal": baseline_sim["eal"],
            "var_95": baseline_sim["var_95"],
            "cvar_95": baseline_sim["cvar_95"],
        },
        "scenario_metrics": {
            "lef": round(scenario_lef, 4),
            "lm_mean": round(scenario_lm_mean, 2),
            "lm_std": baseline_lm_std,
            "eal": scenario_sim["eal"],
            "var_95": scenario_sim["var_95"],
            "cvar_95": scenario_sim["cvar_95"],
        },
        "risk_deltas": {
            "delta_eal": round(delta_eal, 2),
            "delta_var_95": round(delta_var, 2),
            "delta_cvar_95": round(delta_cvar, 2),
            "pct_eal_reduction": round(pct_eal_reduction, 2),
            "pct_var_reduction": round(pct_var_reduction, 2),
        },
        "financial_analysis": {
            "total_spend": round(total_spend, 2),
            "budget": budget,
            "remaining_budget": remaining_budget,
            "budget_status": budget_status,
            "net_benefit": round(delta_eal - total_spend, 2),
            "rosi_percentage": rosi_res["rosi_percentage"],
            "is_positive_roi": rosi_res["is_positive"],
        },
        "selected_controls_count": len(selected_controls),
    }
