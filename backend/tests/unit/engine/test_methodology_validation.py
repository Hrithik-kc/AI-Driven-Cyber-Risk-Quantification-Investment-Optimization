"""Unit tests for Methodology Validation (FR-20).

Validates that documented mathematical models in docs/methodology/formulas.md
match the actual Python engine calculations exactly.
"""

import math
import numpy as np
import pytest

from backend.app.engine.math_engine import run_monte_carlo
from backend.app.engine.roi import calculate_rosi
from backend.app.engine.business_impact import calculate_downtime_loss
from backend.app.engine.prioritization import calculate_finding_priority_score


def test_monte_carlo_eal_convergence():
    """Verify that empirical Monte Carlo EAL converges to theoretical lambda * E[L].

    For lognormal L ~ Lognormal(mu=ln(lm_mean), sigma=lm_std):
    E[L] = lm_mean * exp(sigma^2 / 2)
    Theoretical EAL = lef * lm_mean * exp(sigma^2 / 2)
    """
    lef = 0.20
    lm_mean = 500_000.0
    lm_std = 0.5
    theoretical_eal = lef * lm_mean * math.exp((lm_std ** 2) / 2.0)

    sim_res = run_monte_carlo(
        lef=lef,
        lm_mean=lm_mean,
        lm_std=lm_std,
        iterations=50_000,
        seed=42,
    )

    empirical_eal = sim_res["eal"]
    rel_error = abs(empirical_eal - theoretical_eal) / theoretical_eal
    # Relative error should be within 3% with 50,000 iterations
    assert rel_error < 0.03, f"EAL relative error {rel_error:.4f} exceeds 3% tolerance"


def test_var_and_cvar_ordering():
    """Verify statistical tail risk properties documented in Section 1:

    EAL <= VaR-95 <= CVaR-95
    """
    sim_res = run_monte_carlo(
        lef=0.30,
        lm_mean=300_000.0,
        lm_std=1.0,
        iterations=10_000,
        seed=123,
    )

    eal = sim_res["eal"]
    var_95 = sim_res["var_95"]
    cvar_95 = sim_res["cvar_95"]

    assert eal <= var_95, f"EAL ({eal}) must be <= VaR-95 ({var_95})"
    assert var_95 <= cvar_95, f"VaR-95 ({var_95}) must be <= CVaR-95 ({cvar_95})"


def test_rosi_formula_validation():
    """Verify ROSI equation matches Section 3:

    ROSI = ((Delta_EAL - Cost) / Cost) * 100%
    """
    delta_eal = 80_000.0
    cost = 20_000.0
    expected_rosi = ((delta_eal - cost) / cost) * 100.0  # 300.0%

    res = calculate_rosi(estimated_eal_reduction=delta_eal, annualized_control_cost=cost)
    assert res["rosi_percentage"] == expected_rosi
    assert res["is_positive"] is True
    assert res["status"] == "positive"

    # Zero cost boundary condition
    zero_cost_res = calculate_rosi(estimated_eal_reduction=50_000.0, annualized_control_cost=0.0)
    assert zero_cost_res["is_defined"] is False
    assert zero_cost_res["status"] == "undefined"


def test_downtime_loss_formula_validation():
    """Verify downtime loss and incremental accounting documented in Section 4."""
    hours = 24.0
    rate = 100_000.0
    direct_loss = 500_000.0

    # Case A: Not already included in loss magnitude
    res_incremental = calculate_downtime_loss(
        outage_hours=hours,
        hourly_cost=rate,
        direct_loss=direct_loss,
        already_in_loss_magnitude=False,
    )
    assert res_incremental["gross_downtime_loss"] == 2_400_000.0
    assert res_incremental["incremental_downtime_loss"] == 2_400_000.0
    assert res_incremental["total_financial_loss"] == 2_900_000.0

    # Case B: Already included in loss magnitude (prevent double counting)
    res_double = calculate_downtime_loss(
        outage_hours=hours,
        hourly_cost=rate,
        direct_loss=direct_loss,
        already_in_loss_magnitude=True,
    )
    assert res_double["incremental_downtime_loss"] == 0.0
    assert res_double["total_financial_loss"] == direct_loss


def test_remediation_priority_formula_validation():
    """Verify multi-factor weighting formula documented in Section 5:

    P_base = 0.40*(CVSS*10) + 0.25*(KEV*100) + 0.20*(Exp*100) + 0.15*(Crit*100)
    """
    # Max risk: CVSS 10.0 (40), KEV=True (25), Exposed=True (15), Criticality=Critical (20)
    # Total = 100.0
    res_max = calculate_finding_priority_score(
        cvss_score=10.0,
        known_exploited=True,
        internet_exposed=True,
        asset_criticality="Critical",
    )
    assert res_max["priority_score"] == 100.0
    assert res_max["priority"] == "Critical"
