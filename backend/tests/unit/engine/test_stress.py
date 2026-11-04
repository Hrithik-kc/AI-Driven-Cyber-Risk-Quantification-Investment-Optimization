"""
Unit tests for the FR-27 Stress Testing Engine (Pure calculation logic).

Follows project standards:
- Hand-calculated expected values.
- Edge cases: zero baseline, LEF clamping at 1.0, invalid multipliers, unknown scenario types.
- Reproducibility: same seed produces identical results.
- Input immutability: inputs are never mutated.
"""

import copy
import pytest

from backend.app.engine.stress import (
    SCENARIO_COMBINED_STRESS,
    SCENARIO_CONTROL_FAILURE,
    SCENARIO_CUSTOM,
    SCENARIO_INCREASED_LOSS_SEVERITY,
    SCENARIO_INCREASED_THREAT_FREQUENCY,
    SCENARIO_REDUCED_CONTROL_EFFECTIVENESS,
    apply_controls_to_risk,
    build_stressed_parameters,
    calculate_metric_changes,
    run_single_stress_scenario,
    run_stress_suite,
)


# Sample candidate controls
SAMPLE_CONTROLS = [
    {"id": 1, "name": "WAF", "effectiveness": 0.30, "target": "frequency"},
    {"id": 2, "name": "EDR", "effectiveness": 0.20, "target": "frequency"},
    {"id": 3, "name": "Backup System", "effectiveness": 0.40, "target": "severity"},
]


# ---------------------------------------------------------------------------
# 1. Metric Changes Calculations (Hand-calculated)
# ---------------------------------------------------------------------------

def test_calculate_metric_changes_standard():
    """
    Hand-calculated case:
    Baseline: EAL = $10,000, VaR-95 = $50,000, CVaR-95 = $70,000
    Stressed: EAL = $15,000, VaR-95 = $80,000, CVaR-95 = $105,000

    Expected Absolute Changes:
    delta_eal = 15,000 - 10,000 = +5,000
    delta_var = 80,000 - 50,000 = +30,000
    delta_cvar = 105,000 - 70,000 = +35,000

    Expected Percentage Changes:
    pct_eal = (5,000 / 10,000) * 100 = 50.0%
    pct_var = (30,000 / 50,000) * 100 = 60.0%
    pct_cvar = (35,000 / 70,000) * 100 = 50.0%
    """
    baseline = {"eal": 10_000.0, "var_95": 50_000.0, "cvar_95": 70_000.0}
    stressed = {"eal": 15_000.0, "var_95": 80_000.0, "cvar_95": 105_000.0}

    abs_changes, pct_changes = calculate_metric_changes(baseline, stressed)

    assert abs_changes["delta_eal"] == 5_000.0
    assert abs_changes["delta_var_95"] == 30_000.0
    assert abs_changes["delta_cvar_95"] == 35_000.0

    assert pct_changes["pct_change_eal"] == 50.0
    assert pct_changes["pct_change_var_95"] == 60.0
    assert pct_changes["pct_change_cvar_95"] == 50.0


def test_calculate_metric_changes_zero_baseline():
    """Zero baseline values must not cause division by zero; return 0.0% change."""
    baseline = {"eal": 0.0, "var_95": 0.0, "cvar_95": 0.0}
    stressed = {"eal": 5_000.0, "var_95": 10_000.0, "cvar_95": 15_000.0}

    abs_changes, pct_changes = calculate_metric_changes(baseline, stressed)

    assert abs_changes["delta_eal"] == 5_000.0
    assert pct_changes["pct_change_eal"] == 0.0
    assert pct_changes["pct_change_var_95"] == 0.0
    assert pct_changes["pct_change_cvar_95"] == 0.0


# ---------------------------------------------------------------------------
# 2. Control Application to Risk Parameters (Hand-calculated)
# ---------------------------------------------------------------------------

def test_apply_controls_to_risk():
    """
    Hand-calculated case:
    LEF = 0.50, LM_mean = $100,000
    Controls:
    C1: WAF (eff 0.30, frequency) -> factor = 0.70
    C2: EDR (eff 0.20, frequency) -> factor = 0.80
    Combined freq factor = 0.70 * 0.80 = 0.56
    Effective LEF = 0.50 * 0.56 = 0.28

    C3: Backup (eff 0.40, severity) -> factor = 0.60
    Effective LM = 100,000 * 0.60 = 60,000
    """
    eff_lef, eff_lm = apply_controls_to_risk(0.50, 100_000.0, SAMPLE_CONTROLS)

    assert round(eff_lef, 4) == 0.28
    assert round(eff_lm, 2) == 60_000.0


def test_apply_controls_empty():
    """No controls returns unaltered inputs."""
    eff_lef, eff_lm = apply_controls_to_risk(0.35, 50_000.0, [])
    assert eff_lef == 0.35
    assert eff_lm == 50_000.0


# ---------------------------------------------------------------------------
# 3. Parameter Stressing Scenarios
# ---------------------------------------------------------------------------

def test_stress_increased_threat_frequency():
    """
    Hand-calculated case:
    Baseline LEF = 0.30, default frequency_multiplier = 2.0
    Stressed LEF = 0.30 * 2.0 = 0.60
    LM and controls remain unchanged.
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.30,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_type=SCENARIO_INCREASED_THREAT_FREQUENCY,
    )

    assert round(s_lef, 4) == 0.60
    assert s_lm == 50_000.0
    assert applied["frequency_multiplier"] == 2.0
    assert len(warnings) == 0


def test_stress_increased_threat_frequency_clamping():
    """
    Hand-calculated case:
    Baseline LEF = 0.70, multiplier = 2.0
    Calculated = 1.40 -> clamped to 1.0
    Warning must be emitted.
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.70,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=[],
        scenario_type=SCENARIO_INCREASED_THREAT_FREQUENCY,
    )

    assert s_lef == 1.0
    assert any("clamped" in w.lower() for w in warnings)


def test_stress_reduced_control_effectiveness():
    """
    Hand-calculated case:
    Default effectiveness_multiplier = 0.50 (50% reduction).
    Original:
    C1 eff = 0.30 -> Stressed: 0.30 * 0.50 = 0.15
    C2 eff = 0.20 -> Stressed: 0.20 * 0.50 = 0.10
    C3 eff = 0.40 -> Stressed: 0.40 * 0.50 = 0.20
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.40,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_type=SCENARIO_REDUCED_CONTROL_EFFECTIVENESS,
    )

    assert s_lef == 0.40
    assert s_lm == 50_000.0
    assert applied["effectiveness_multiplier"] == 0.50

    eff_map = {c["id"]: c["effectiveness"] for c in s_ctrl}
    assert round(eff_map[1], 4) == 0.15
    assert round(eff_map[2], 4) == 0.10
    assert round(eff_map[3], 4) == 0.20


def test_stress_increased_loss_severity():
    """
    Hand-calculated case:
    Baseline LM_mean = $40,000, default severity_multiplier = 1.5
    Stressed LM_mean = 40,000 * 1.5 = $60,000
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.25,
        baseline_lm_mean=40_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_type=SCENARIO_INCREASED_LOSS_SEVERITY,
    )

    assert s_lef == 0.25
    assert s_lm == 60_000.0
    assert applied["severity_multiplier"] == 1.5


def test_stress_combined():
    """
    Combined Stress applies:
    LEF * 2.0 (0.25 * 2.0 = 0.50)
    LM_mean * 1.5 (40,000 * 1.5 = 60,000)
    Control effectiveness * 0.50 (C1: 0.30 -> 0.15)
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.25,
        baseline_lm_mean=40_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_type=SCENARIO_COMBINED_STRESS,
    )

    assert round(s_lef, 4) == 0.50
    assert round(s_lm, 2) == 60_000.0
    assert s_ctrl[0]["effectiveness"] == 0.15


def test_stress_control_failure():
    """
    Hand-calculated case:
    Failing control ID 1 (WAF) and ID 3 (Backup System).
    C1 effectiveness -> 0.0
    C2 effectiveness remains 0.20
    C3 effectiveness -> 0.0
    """
    s_lef, s_lm, s_std, s_ctrl, applied, warnings = build_stressed_parameters(
        baseline_lef=0.30,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_type=SCENARIO_CONTROL_FAILURE,
        failed_control_ids=[1, 3],
    )

    eff_map = {c["id"]: c["effectiveness"] for c in s_ctrl}
    assert eff_map[1] == 0.0
    assert eff_map[2] == 0.20
    assert eff_map[3] == 0.0
    assert applied["actually_failed_controls_count"] == 2


def test_input_immutability():
    """Verify that build_stressed_parameters does not mutate original input objects."""
    orig_controls = copy.deepcopy(SAMPLE_CONTROLS)
    controls_copy = copy.deepcopy(SAMPLE_CONTROLS)

    build_stressed_parameters(
        baseline_lef=0.40,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=controls_copy,
        scenario_type=SCENARIO_COMBINED_STRESS,
    )

    assert controls_copy == orig_controls


# ---------------------------------------------------------------------------
# 4. Error Handling and Validation
# ---------------------------------------------------------------------------

def test_invalid_multipliers():
    """Non-positive multipliers or invalid bounds must raise ValueError."""
    # Negative frequency multiplier
    with pytest.raises(ValueError, match="frequency_multiplier must be > 0"):
        build_stressed_parameters(
            0.3, 50_000, 1.0, [], SCENARIO_INCREASED_THREAT_FREQUENCY, frequency_multiplier=-1.0
        )

    # Effectiveness multiplier out of range [0, 1]
    with pytest.raises(ValueError, match="effectiveness_multiplier must be between 0.0 and 1.0"):
        build_stressed_parameters(
            0.3, 50_000, 1.0, [], SCENARIO_REDUCED_CONTROL_EFFECTIVENESS, effectiveness_multiplier=1.5
        )

    # Negative severity multiplier
    with pytest.raises(ValueError, match="severity_multiplier must be > 0"):
        build_stressed_parameters(
            0.3, 50_000, 1.0, [], SCENARIO_INCREASED_LOSS_SEVERITY, severity_multiplier=0.0
        )


def test_unsupported_scenario_type():
    """Unrecognized scenario types must raise ValueError."""
    with pytest.raises(ValueError, match="Unsupported scenario type"):
        build_stressed_parameters(
            0.3, 50_000, 1.0, [], "apocalypse_mode"
        )


# ---------------------------------------------------------------------------
# 5. Reproducibility & Simulation Execution
# ---------------------------------------------------------------------------

def test_stress_reproducibility_with_seed():
    """Same seed and inputs must produce bit-for-bit identical results."""
    run1 = run_single_stress_scenario(
        baseline_lef=0.30,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_config={"scenario_type": SCENARIO_INCREASED_THREAT_FREQUENCY},
        iterations=5_000,
        seed=12345,
    )

    run2 = run_single_stress_scenario(
        baseline_lef=0.30,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        scenario_config={"scenario_type": SCENARIO_INCREASED_THREAT_FREQUENCY},
        iterations=5_000,
        seed=12345,
    )

    assert run1["stressed_metrics"]["eal"] == run2["stressed_metrics"]["eal"]
    assert run1["stressed_metrics"]["var_95"] == run2["stressed_metrics"]["var_95"]
    assert run1["stressed_metrics"]["cvar_95"] == run2["stressed_metrics"]["cvar_95"]
    assert run1["absolute_changes"] == run2["absolute_changes"]
    assert run1["percentage_changes"] == run2["percentage_changes"]


def test_run_stress_suite_defaults():
    """Default suite runs all 5 PRD scenarios and computes summary statistics."""
    res = run_stress_suite(
        baseline_lef=0.30,
        baseline_lm_mean=50_000.0,
        baseline_lm_std=1.0,
        controls=SAMPLE_CONTROLS,
        iterations=2_000,
        seed=42,
    )

    assert "baseline_metrics" in res
    assert "scenarios" in res
    assert len(res["scenarios"]) == 5

    scenario_types = [s["scenario_type"] for s in res["scenarios"]]
    assert SCENARIO_INCREASED_THREAT_FREQUENCY in scenario_types
    assert SCENARIO_REDUCED_CONTROL_EFFECTIVENESS in scenario_types
    assert SCENARIO_INCREASED_LOSS_SEVERITY in scenario_types
    assert SCENARIO_COMBINED_STRESS in scenario_types
    assert SCENARIO_CONTROL_FAILURE in scenario_types

    # Combined stress must produce the highest or tied EAL increase
    summary = res["summary"]
    assert summary["total_scenarios_evaluated"] == 5
    assert summary["worst_case_scenario"]["scenario_type"] == SCENARIO_COMBINED_STRESS
    assert summary["max_eal_increase"] > 0
