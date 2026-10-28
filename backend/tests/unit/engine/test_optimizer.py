"""
Unit tests for the budget-constrained control optimizer.

Tests follow AGENTS.md rules:
- Hand-calculated expected values for pure engine logic.
- Tests edge cases: zero budget, mandatory constraints, excluded constraints,
  dependency constraints, infeasibility when mandatory controls exceed budget,
  tail-risk VaR/CVaR before-and-after comparison.
- Spend must NEVER exceed budget.
"""

import pytest

from backend.app.engine.optimizer.solve import (
    optimize_control_portfolio,
    solve_investment_optimization,
)
from backend.app.engine.math_engine import optimize_investments


SAMPLE_CONTROLS = [
    {
        "id": 1,
        "name": "WAF",
        "cost": 15_000.0,
        "effectiveness": 0.30,
        "rationale": "Filters malicious web traffic",
    },
    {
        "id": 2,
        "name": "EDR",
        "cost": 20_000.0,
        "effectiveness": 0.35,
        "rationale": "Detects and isolates endpoint attacks",
    },
    {
        "id": 3,
        "name": "MFA Rollout",
        "cost": 10_000.0,
        "effectiveness": 0.25,
        "rationale": "Prevents unauthorized credential access",
    },
]


def test_basic_knapsack_eal_minimization():
    """
    Hand-calculated case:
    Baseline EAL = $100,000. Budget = $30,000.
    C1: Cost 15k, eff 0.30 -> reduction 30k
    C2: Cost 20k, eff 0.35 -> reduction 35k
    C3: Cost 10k, eff 0.25 -> reduction 25k

    Feasible combinations under 30k:
    - {C1, C3}: Cost = 25k, reduction = 55k, residual EAL = 45k
    - {C2, C3}: Cost = 30k, reduction = 60k, residual EAL = 40k  <-- OPTIMAL
    - {C1}: Cost 15k, reduction 30k
    - {C2}: Cost 20k, reduction 35k
    - {C3}: Cost 10k, reduction 25k

    Optimal result must select C2 and C3.
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=30_000.0,
    )

    assert res["is_feasible"] is True
    assert res["status"] == "Optimal"
    assert res["total_cost"] == 30_000.0
    assert res["remaining_budget"] == 0.0
    assert res["baseline_eal"] == 100_000.0
    assert res["estimated_eal_reduction"] == 60_000.0
    assert res["residual_eal"] == 40_000.0

    selected_ids = {c["id"] for c in res["selected_controls"]}
    assert selected_ids == {2, 3}
    assert res["total_cost"] <= 30_000.0


def test_mandatory_control_constraint():
    """
    Hand-calculated case:
    Same controls, budget = $30,000.
    C1 is mandatory (cost 15k).
    Remaining budget for other controls = 15k.
    C2 costs 20k > 15k (cannot be selected).
    C3 costs 10k <= 15k (can be selected, reduction 25k).

    Optimal selection must be {C1, C3}.
    Total cost: 25k, Remaining: 5k, Reduction: 55k, Residual: 45k.
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=30_000.0,
        mandatory_controls=[1],
    )

    assert res["is_feasible"] is True
    assert res["status"] == "Optimal"
    selected_ids = {c["id"] for c in res["selected_controls"]}
    assert selected_ids == {1, 3}
    assert res["total_cost"] == 25_000.0
    assert res["remaining_budget"] == 5_000.0
    assert res["residual_eal"] == 45_000.0
    assert res["estimated_eal_reduction"] == 55_000.0


def test_excluded_control_constraint():
    """
    If C2 is excluded, optimal choice under $30,000 from {C1, C3} is {C1, C3}.
    Total cost: 25k, Reduction: 55k, Residual: 45k.
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=30_000.0,
        excluded_controls=[2],
    )

    assert res["is_feasible"] is True
    selected_ids = {c["id"] for c in res["selected_controls"]}
    assert selected_ids == {1, 3}
    assert 2 not in selected_ids


def test_dependency_constraint():
    """
    Control 4 costs $5,000 and reduces EAL by 20% ($20,000).
    Control 4 depends on Control 1 (Cost $15,000).
    Budget = $12,000.

    Without dependency, Control 4 (5k) would be selected.
    With dependency on Control 1, Control 4 requires Control 1 (total 20k > 12k).
    Therefore, Control 4 cannot be selected.
    Only Control 3 (10k, reduction 25k) is feasible under $12,000.
    """
    controls = [
        *SAMPLE_CONTROLS,
        {
            "id": 4,
            "name": "Advanced WAF Rules",
            "cost": 5_000.0,
            "effectiveness": 0.20,
            "dependencies": [1],
        },
    ]

    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=controls,
        budget=12_000.0,
    )

    assert res["is_feasible"] is True
    selected_ids = {c["id"] for c in res["selected_controls"]}
    assert 4 not in selected_ids
    assert selected_ids == {3}
    assert res["total_cost"] == 10_000.0
    assert res["remaining_budget"] == 2_000.0


def test_infeasible_budget_exceeded_by_mandatory_control():
    """
    The system shall not return a portfolio that exceeds the configured budget.
    If constraints cannot be satisfied, it shall report infeasibility clearly.
    Budget = $10,000. Mandatory control 1 costs $15,000.
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=10_000.0,
        mandatory_controls=[1],
    )

    assert res["is_feasible"] is False
    assert res["status"] == "Infeasible"
    assert res["selected_controls"] == []
    assert res["total_cost"] == 0.0
    assert res["total_cost"] <= 10_000.0
    assert "budget" in res["infeasibility_reason"].lower()


def test_infeasible_mandatory_depends_on_excluded():
    """
    If mandatory control depends on an excluded control, report infeasibility.
    """
    controls = [
        *SAMPLE_CONTROLS,
        {
            "id": 4,
            "name": "Advanced WAF Rules",
            "cost": 5_000.0,
            "effectiveness": 0.20,
            "dependencies": [1],
        },
    ]

    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=controls,
        budget=50_000.0,
        mandatory_controls=[4],
        excluded_controls=[1],
    )

    assert res["is_feasible"] is False
    assert res["status"] == "Infeasible"
    assert "dependency" in res["infeasibility_reason"].lower() or "excluded" in res["infeasibility_reason"].lower()


def test_zero_budget_and_empty_portfolio():
    """
    Budget = 0.
    Should select no controls, total_cost = 0, remaining = 0, residual EAL = baseline EAL.
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=0.0,
    )

    assert res["is_feasible"] is True
    assert res["selected_controls"] == []
    assert res["total_cost"] == 0.0
    assert res["remaining_budget"] == 0.0
    assert res["residual_eal"] == 100_000.0
    assert res["estimated_eal_reduction"] == 0.0


def test_tail_risk_var_and_cvar_comparison():
    """
    VaR and CVaR shall be compared before and after optimization where calculated.
    Baseline EAL = 100,000. Baseline VaR = 250,000. Baseline CVaR = 350,000.
    Optimal reduction = 60,000 (residual EAL = 40,000, 40% of baseline).
    Residual VaR = 100,000 (250,000 * 0.4).
    Residual CVaR = 140,000 (350,000 * 0.4).
    """
    res = optimize_control_portfolio(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=30_000.0,
        baseline_var=250_000.0,
        baseline_cvar=350_000.0,
    )

    assert res["baseline_var"] == 250_000.0
    assert res["residual_var"] == 100_000.0
    assert res["baseline_cvar"] == 350_000.0
    assert res["residual_cvar"] == 140_000.0
    assert res["var_reduction"] == 150_000.0
    assert res["cvar_reduction"] == 210_000.0


def test_math_engine_wrapper_backwards_compatibility():
    """
    Verify backend/app/engine/math_engine.py optimize_investments wrapper
    supports the updated EAL logic while maintaining robust compatibility.
    """
    res = optimize_investments(
        baseline_eal=100_000.0,
        controls=SAMPLE_CONTROLS,
        budget=30_000.0,
        baseline_var=200_000.0,
        baseline_cvar=300_000.0,
    )

    assert res["status"] == "Optimal"
    assert res["total_cost"] == 30_000.0
    assert res["remaining_budget"] == 0.0
    assert res["baseline_eal"] == 100_000.0
    assert res["residual_eal"] == 40_000.0
    assert res["estimated_eal_reduction"] == 60_000.0
    assert "selected_controls" in res
    for ctrl in res["selected_controls"]:
        assert "rationale" in ctrl
