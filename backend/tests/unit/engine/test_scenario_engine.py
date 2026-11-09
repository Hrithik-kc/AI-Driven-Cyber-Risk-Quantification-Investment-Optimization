"""Unit tests for pure scenario calculation engine (FR-12)."""

import pytest
from backend.app.engine.scenario_engine import evaluate_scenario_risk


def test_evaluate_scenario_risk_basic():
    """Test basic scenario calculation with control mitigations."""
    res = evaluate_scenario_risk(
        baseline_lef=0.2,
        baseline_lm_mean=500_000.0,
        baseline_lm_std=1.0,
        selected_controls=[
            {"id": "ctrl-1", "name": "MFA", "effectiveness": 0.4, "cost": 25_000, "target_parameter": "frequency"},
            {"id": "ctrl-2", "name": "EDR", "effectiveness": 0.3, "cost": 35_000, "target_parameter": "severity"},
        ],
        budget=100_000.0,
        iterations=5_000,
        seed=42,
    )

    assert "baseline_metrics" in res
    assert "scenario_metrics" in res
    assert "risk_deltas" in res
    assert "financial_analysis" in res
    assert res["financial_analysis"]["total_spend"] == 60_000.0
    assert res["financial_analysis"]["budget_status"] == "within_budget"
    assert res["financial_analysis"]["remaining_budget"] == 40_000.0
    # Scenario EAL should be strictly less than baseline EAL due to controls
    assert res["scenario_metrics"]["eal"] < res["baseline_metrics"]["eal"]
    assert res["risk_deltas"]["delta_eal"] > 0
    assert res["risk_deltas"]["pct_eal_reduction"] > 0


def test_evaluate_scenario_risk_parameter_overrides():
    """Test scenario with threat frequency and severity multiplier overrides."""
    res = evaluate_scenario_risk(
        baseline_lef=0.1,
        baseline_lm_mean=100_000.0,
        baseline_lm_std=0.8,
        selected_controls=[],
        parameter_overrides={
            "frequency_multiplier": 1.5,
            "severity_multiplier": 1.2,
        },
        iterations=5_000,
        seed=101,
    )

    # Without controls and with >1.0 multipliers, scenario risk should increase
    assert res["scenario_metrics"]["eal"] > res["baseline_metrics"]["eal"]
    assert res["risk_deltas"]["delta_eal"] < 0  # negative delta indicates increased risk


def test_evaluate_scenario_budget_exceeded():
    """Test budget limit exceeded behavior."""
    res = evaluate_scenario_risk(
        baseline_lef=0.2,
        baseline_lm_mean=200_000.0,
        baseline_lm_std=1.0,
        selected_controls=[
            {"id": "ctrl-1", "name": "Costly Control", "effectiveness": 0.5, "cost": 80_000},
        ],
        budget=50_000.0,
        iterations=2_000,
    )

    assert res["financial_analysis"]["budget_status"] == "exceeded_budget"
    assert res["financial_analysis"]["remaining_budget"] == -30_000.0
