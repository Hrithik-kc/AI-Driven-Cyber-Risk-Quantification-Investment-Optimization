"""
Unit tests for Control Effects Engine (FR-13 & PRD Section 5.7).

Follows AGENTS.md rules:
- Hand-calculated expected values.
- Edge cases: zero controls, single control, multiple overlapping controls, out of bounds.
- PURE engine verification.
"""

import pytest
from backend.app.engine.control_effects import calculate_mitigated_parameters


def test_control_effects_empty_list():
    """No controls results in 0% reduction and unchanged parameters."""
    res = calculate_mitigated_parameters(baseline_lef=0.4, baseline_lm=1_000_000.0, controls=[])
    assert res["residual_lef"] == 0.4
    assert res["residual_lm"] == 1_000_000.0
    assert res["frequency_reduction_pct"] == 0.0
    assert res["severity_reduction_pct"] == 0.0


def test_control_effects_single_frequency_control():
    """Single control targeting frequency: LEF reduces by effectiveness, LM unchanged."""
    controls = [{"name": "MFA", "effectiveness": 0.50, "effect_target": "frequency"}]
    res = calculate_mitigated_parameters(baseline_lef=0.4, baseline_lm=1_000_000.0, controls=controls)
    assert res["residual_lef"] == 0.2
    assert res["residual_lm"] == 1_000_000.0
    assert res["frequency_reduction_pct"] == 50.0
    assert res["severity_reduction_pct"] == 0.0


def test_control_effects_single_severity_control():
    """Single control targeting severity: LM reduces by effectiveness, LEF unchanged."""
    controls = [{"name": "Backups", "effectiveness": 0.40, "effect_target": "severity"}]
    res = calculate_mitigated_parameters(baseline_lef=0.4, baseline_lm=1_000_000.0, controls=controls)
    assert res["residual_lef"] == 0.4
    assert res["residual_lm"] == 600_000.0
    assert res["frequency_reduction_pct"] == 0.0
    assert res["severity_reduction_pct"] == 40.0


def test_control_effects_diminishing_marginal_returns():
    """Two controls on same parameter produce diminishing returns (not naive addition)."""
    controls = [
        {"name": "WAF", "effectiveness": 0.30, "effect_target": "frequency"},
        {"name": "IPS", "effectiveness": 0.30, "effect_target": "frequency"},
    ]
    # combined: 1 - (1 - 0.30) * (1 - 0.30 * 0.85) = 1 - 0.70 * (1 - 0.255) = 1 - 0.70 * 0.745 = 1 - 0.5215 = 0.4785 (47.85%)
    res = calculate_mitigated_parameters(baseline_lef=0.5, baseline_lm=500_000.0, controls=controls)
    assert res["frequency_reduction_pct"] == 47.85
    assert res["residual_lef"] < 0.5


def test_control_effects_invalid_inputs():
    """Negative values and invalid probabilities raise ValueError."""
    with pytest.raises(ValueError, match="baseline_lef must be between"):
        calculate_mitigated_parameters(baseline_lef=1.5, baseline_lm=100_000.0, controls=[])

    with pytest.raises(ValueError, match="baseline_lm must be non-negative"):
        calculate_mitigated_parameters(baseline_lef=0.5, baseline_lm=-50_000.0, controls=[])
