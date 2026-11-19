"""
Business Impact & Operational Downtime Analysis Engine (FR-25, Section 5.6).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1 & architecture rules:
- Downtime Loss = Outage Duration (Hours) x Downtime Cost Per Hour.
- Prevent double-counting: if downtime loss is already accounted for inside
  the incident loss magnitude, do not add it again to total loss.
- Support asset-level and business-service-level calculations.
- Support multi-asset / multi-service aggregations.
- Integrate downtime loss into the Monte Carlo financial risk engine.
- Preserve consistent units (INR / annual) and deterministic reproducibility with seeds.
"""

from __future__ import annotations

import copy
import math
from typing import Any

from backend.app.engine.math_engine import run_monte_carlo


def calculate_downtime_loss(
    outage_hours: float,
    hourly_cost: float,
    direct_loss: float = 0.0,
    already_in_loss_magnitude: bool = False,
    cost_categories: list[str] | dict[str, float] | None = None,
) -> dict[str, Any]:
    """Calculate the financial impact of operational downtime.

    Parameters
    ----------
    outage_hours : float
        Duration of system or service disruption in hours (>= 0.0).
    hourly_cost : float
        Financial cost per hour of operational disruption (>= 0.0).
    direct_loss : float, default 0.0
        Non-downtime direct costs (e.g. incident response, forensic fees, ransom, legal).
    already_in_loss_magnitude : bool, default False
        True if the incident loss magnitude assumption already subsumes business interruption.
        When True, downtime loss is reported informationally but incremental addition to
        total loss is suppressed to avoid double-counting.
    cost_categories : list[str] | dict[str, float] | None
        Optional category list or breakdown of cost weights.

    Returns
    -------
    dict[str, Any]
        Dictionary containing calculated losses, flags, and explanatory notes.
    """
    if outage_hours < 0.0 or math.isnan(outage_hours) or math.isinf(outage_hours):
        raise ValueError(f"Outage hours must be a non-negative finite number, got {outage_hours}")
    if hourly_cost < 0.0 or math.isnan(hourly_cost) or math.isinf(hourly_cost):
        raise ValueError(f"Hourly downtime cost must be a non-negative finite number, got {hourly_cost}")
    if direct_loss < 0.0 or math.isnan(direct_loss) or math.isinf(direct_loss):
        raise ValueError(f"Direct loss must be a non-negative finite number, got {direct_loss}")

    gross_downtime_loss = round(float(outage_hours * hourly_cost), 2)

    # Double-counting safeguard
    if already_in_loss_magnitude:
        incremental_downtime_loss = 0.0
        total_loss = round(float(direct_loss), 2)
        double_counting_prevented = True
        explanation = (
            f"Downtime loss of {gross_downtime_loss:,.2f} is already included in the incident "
            "loss magnitude assumption; incremental downtime loss set to 0.0 to prevent double-counting."
        )
    else:
        incremental_downtime_loss = gross_downtime_loss
        total_loss = round(float(direct_loss + gross_downtime_loss), 2)
        double_counting_prevented = False
        explanation = (
            f"Downtime loss of {gross_downtime_loss:,.2f} calculated from {outage_hours} hours "
            f"at {hourly_cost:,.2f}/hr, combined with direct loss of {direct_loss:,.2f}."
        )

    # Category breakdown handling
    breakdown: dict[str, float] = {}
    if isinstance(cost_categories, dict) and cost_categories:
        total_weight = sum(cost_categories.values())
        if total_weight > 0:
            for cat, weight in cost_categories.items():
                breakdown[cat] = round(gross_downtime_loss * (weight / total_weight), 2)
    elif isinstance(cost_categories, list) and cost_categories:
        n = len(cost_categories)
        if n > 0:
            share = round(gross_downtime_loss / n, 2)
            for cat in cost_categories:
                breakdown[cat] = share

    return {
        "outage_duration_hours": outage_hours,
        "hourly_downtime_cost": hourly_cost,
        "gross_downtime_loss": gross_downtime_loss,
        "direct_loss": round(float(direct_loss), 2),
        "incremental_downtime_loss": incremental_downtime_loss,
        "total_financial_loss": total_loss,
        "already_in_loss_magnitude": already_in_loss_magnitude,
        "double_counting_prevented": double_counting_prevented,
        "category_breakdown": breakdown,
        "rationale": explanation,
    }


def calculate_asset_business_impact(
    asset_id: str,
    asset_name: str | None = None,
    criticality: str = "Medium",
    service_id: str | None = None,
    outage_hours: float = 0.0,
    hourly_cost: float = 0.0,
    direct_loss: float = 0.0,
    already_in_loss_magnitude: bool = False,
    cost_categories: list[str] | dict[str, float] | None = None,
) -> dict[str, Any]:
    """Calculate business impact for a specific asset and link to its service context.

    Parameters
    ----------
    asset_id : str
        Unique identifier of the organizational asset.
    asset_name : str | None
        Human-readable asset label.
    criticality : str, default 'Medium'
        Asset criticality ('Critical', 'High', 'Medium', 'Low').
    service_id : str | None
        Associated business service identifier.
    outage_hours : float
        Outage duration in hours.
    hourly_cost : float
        Hourly business downtime cost.
    direct_loss : float
        Direct non-downtime financial loss.
    already_in_loss_magnitude : bool
        Flag indicating whether loss magnitude already incorporates downtime.
    cost_categories : list[str] | dict[str, float] | None
        Optional cost category breakdown.

    Returns
    -------
    dict[str, Any]
        Impact record for the asset.
    """
    loss_calc = calculate_downtime_loss(
        outage_hours=outage_hours,
        hourly_cost=hourly_cost,
        direct_loss=direct_loss,
        already_in_loss_magnitude=already_in_loss_magnitude,
        cost_categories=cost_categories,
    )

    result = copy.deepcopy(loss_calc)
    result["asset_id"] = asset_id
    result["asset_name"] = asset_name or asset_id
    result["criticality"] = criticality
    result["service_id"] = service_id
    return result


def aggregate_business_impact(impact_items: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate business impact results across multiple assets or services.

    Parameters
    ----------
    impact_items : list[dict[str, Any]]
        List of impact dictionaries generated by `calculate_downtime_loss` or
        `calculate_asset_business_impact`.

    Returns
    -------
    dict[str, Any]
        Aggregated summary including totals, criticality breakdown, and double-counting counts.
    """
    if not impact_items:
        return {
            "total_items": 0,
            "total_gross_downtime_loss": 0.0,
            "total_incremental_downtime_loss": 0.0,
            "total_direct_loss": 0.0,
            "total_financial_loss": 0.0,
            "total_outage_hours": 0.0,
            "critical_items_count": 0,
            "double_counting_preventions_count": 0,
            "criticality_breakdown": {
                "Critical": 0.0,
                "High": 0.0,
                "Medium": 0.0,
                "Low": 0.0,
            },
        }

    total_gross = 0.0
    total_incremental = 0.0
    total_direct = 0.0
    total_loss = 0.0
    total_hours = 0.0
    critical_count = 0
    prevented_count = 0

    criticality_totals: dict[str, float] = {
        "Critical": 0.0,
        "High": 0.0,
        "Medium": 0.0,
        "Low": 0.0,
    }

    for item in impact_items:
        g = float(item.get("gross_downtime_loss", 0.0))
        inc = float(item.get("incremental_downtime_loss", 0.0))
        d = float(item.get("direct_loss", 0.0))
        tot = float(item.get("total_financial_loss", 0.0))
        hrs = float(item.get("outage_duration_hours", 0.0))
        crit = str(item.get("criticality", "Medium")).capitalize()

        total_gross += g
        total_incremental += inc
        total_direct += d
        total_loss += tot
        total_hours += hrs

        if crit in criticality_totals:
            criticality_totals[crit] += tot
        else:
            criticality_totals[crit] = tot

        if crit == "Critical":
            critical_count += 1
        if item.get("double_counting_prevented", False):
            prevented_count += 1

    return {
        "total_items": len(impact_items),
        "total_gross_downtime_loss": round(total_gross, 2),
        "total_incremental_downtime_loss": round(total_incremental, 2),
        "total_direct_loss": round(total_direct, 2),
        "total_financial_loss": round(total_loss, 2),
        "total_outage_hours": round(total_hours, 2),
        "critical_items_count": critical_count,
        "double_counting_preventions_count": prevented_count,
        "criticality_breakdown": {k: round(v, 2) for k, v in criticality_totals.items()},
    }


def integrate_downtime_with_risk(
    lef: float,
    base_lm_mean: float,
    base_lm_std: float,
    downtime_loss: float,
    already_subsumed: bool = False,
    iterations: int = 10000,
    random_seed: int | None = 42,
) -> dict[str, Any]:
    """Integrate operational downtime loss into the Monte Carlo financial risk engine.

    Evaluates baseline risk against risk with incremental downtime loss included.

    Parameters
    ----------
    lef : float
        Loss Event Frequency per year (0.0 to 1.0).
    base_lm_mean : float
        Baseline mean loss magnitude ($).
    base_lm_std : float
        Baseline lognormal standard deviation (sigma).
    downtime_loss : float
        Operational downtime loss ($).
    already_subsumed : bool, default False
        If True, downtime is already part of base_lm_mean and will not be added again.
    iterations : int, default 10000
        Number of Monte Carlo trials.
    random_seed : int | None, default 42
        Reproducible simulation seed.

    Returns
    -------
    dict[str, Any]
        Baseline metrics, integrated metrics, delta changes, and double-counting status.
    """
    if lef < 0.0 or lef > 1.0:
        raise ValueError(f"LEF must be between 0.0 and 1.0, got {lef}")
    if base_lm_mean <= 0.0:
        raise ValueError(f"base_lm_mean must be strictly positive, got {base_lm_mean}")
    if base_lm_std < 0.0:
        raise ValueError(f"base_lm_std must be non-negative, got {base_lm_std}")
    if downtime_loss < 0.0:
        raise ValueError(f"downtime_loss must be non-negative, got {downtime_loss}")

    # Baseline simulation
    baseline_sim = run_monte_carlo(
        lef=lef,
        lm_mean=base_lm_mean,
        lm_std=base_lm_std,
        iterations=iterations,
        seed=random_seed,
    )

    if already_subsumed:
        integrated_lm_mean = base_lm_mean
        double_counting_prevented = True
        explanation = (
            "Downtime loss is marked as already subsumed in baseline loss magnitude. "
            "Integrated risk parameters remain identical to baseline to prevent double-counting."
        )
    else:
        integrated_lm_mean = base_lm_mean + downtime_loss
        double_counting_prevented = False
        explanation = (
            f"Added {downtime_loss:,.2f} incremental downtime loss to mean loss magnitude "
            f"({base_lm_mean:,.2f} -> {integrated_lm_mean:,.2f})."
        )

    # Integrated simulation (using identical seed for fair comparison)
    integrated_sim = run_monte_carlo(
        lef=lef,
        lm_mean=integrated_lm_mean,
        lm_std=base_lm_std,
        iterations=iterations,
        seed=random_seed,
    )

    b_eal = baseline_sim["eal"]
    i_eal = integrated_sim["eal"]
    b_var = baseline_sim["var_95"]
    i_var = integrated_sim["var_95"]
    b_cvar = baseline_sim["cvar_95"]
    i_cvar = integrated_sim["cvar_95"]

    delta_eal = round(i_eal - b_eal, 2)
    delta_var = round(i_var - b_var, 2)
    delta_cvar = round(i_cvar - b_cvar, 2)

    pct_eal = round((delta_eal / b_eal) * 100.0, 2) if b_eal > 0.0 else 0.0
    pct_var = round((delta_var / b_var) * 100.0, 2) if b_var > 0.0 else 0.0
    pct_cvar = round((delta_cvar / b_cvar) * 100.0, 2) if b_cvar > 0.0 else 0.0

    return {
        "baseline_metrics": {
            "eal": b_eal,
            "var_95": b_var,
            "cvar_95": b_cvar,
            "lm_mean": base_lm_mean,
            "lef": lef,
        },
        "integrated_metrics": {
            "eal": i_eal,
            "var_95": i_var,
            "cvar_95": i_cvar,
            "lm_mean": integrated_lm_mean,
            "lef": lef,
        },
        "metric_changes": {
            "delta_eal": delta_eal,
            "percentage_change_eal": pct_eal,
            "delta_var_95": delta_var,
            "percentage_change_var_95": pct_var,
            "delta_cvar_95": delta_cvar,
            "percentage_change_cvar_95": pct_cvar,
        },
        "downtime_loss_applied": 0.0 if already_subsumed else downtime_loss,
        "double_counting_prevented": double_counting_prevented,
        "rationale": explanation,
    }
