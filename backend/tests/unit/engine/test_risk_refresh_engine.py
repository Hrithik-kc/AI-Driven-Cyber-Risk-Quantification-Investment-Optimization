"""Unit tests for Risk Refresh Engine (FR-23).

Tests pure calculation logic:
- calculate_asset_risk_impact with hand-calculated expected values.
- should_trigger_refresh decision rules.
- evaluate_risk_change delta calculation.
- Edge cases: zero asset value, extreme values, negative inputs.
"""

import pytest

from backend.app.engine.risk_refresh import (
    calculate_asset_risk_impact,
    should_trigger_refresh,
    evaluate_risk_change,
)


def test_calculate_asset_risk_impact_baseline():
    """Verify hand-calculated risk impact for an asset with known vulnerabilities."""
    # Asset: value=500,000, criticality=High (1.25), exposed=True (1.3) -> multiplier = 1.625
    # Vuln 1: CVSS 9.8 (>=9.0 -> +0.05), is_kev=True (+0.08) -> vuln_factor = 0.13
    # Vuln 2: CVSS 7.2 (>=7.0 -> +0.02), is_kev=False -> vuln_factor = 0.02
    # Total additional LEF = 0.15
    # Adjusted LEF = 0.2 + (0.15 * 1.625 * 0.5) = 0.2 + 0.121875 = 0.3219
    # Base LM = max(100,000, 500,000 * 0.1) = 100,000
    # Adjusted LM = 100,000 * 1.25 = 125,000.0
    vulns = [
        {"cvss_score": 9.8, "known_exploited": True},
        {"cvss_score": 7.2, "known_exploited": False},
    ]
    lef, lm_mean, lm_std = calculate_asset_risk_impact(
        asset_value=500_000.0,
        vulnerabilities=vulns,
        baseline_lef=0.2,
        baseline_lm_mean=100_000.0,
        baseline_lm_std=0.5,
        internet_exposed=True,
        criticality="High",
    )
    assert lef == pytest.approx(0.3219, abs=0.001)
    assert lm_mean == 125_000.0
    assert lm_std == 0.5


def test_calculate_asset_risk_impact_zero_asset_value():
    """Verify zero asset value uses baseline_lm_mean safely."""
    lef, lm_mean, lm_std = calculate_asset_risk_impact(
        asset_value=0.0,
        vulnerabilities=[],
        baseline_lef=0.1,
        baseline_lm_mean=50_000.0,
        criticality="Medium",
    )
    assert lef == 0.1
    assert lm_mean == 50_000.0
    assert lm_std == 0.5


def test_calculate_asset_risk_impact_extreme_bounds():
    """Verify LEF never exceeds 0.99 even with dozens of KEVs."""
    vulns = [{"cvss_score": 10.0, "is_kev": True}] * 50
    lef, lm_mean, _ = calculate_asset_risk_impact(
        asset_value=10_000_000.0,
        vulnerabilities=vulns,
        baseline_lef=0.5,
        baseline_lm_mean=1_000_000.0,
        internet_exposed=True,
        criticality="Critical",
    )
    assert lef <= 0.99
    assert lm_mean > 0


def test_calculate_asset_risk_impact_invalid_inputs():
    """Invalid negative or out of bound values raise ValueError."""
    with pytest.raises(ValueError, match="baseline_lef"):
        calculate_asset_risk_impact(asset_value=100, vulnerabilities=[], baseline_lef=-0.1)
    with pytest.raises(ValueError, match="asset_value"):
        calculate_asset_risk_impact(asset_value=-100, vulnerabilities=[], baseline_lef=0.2)
    with pytest.raises(ValueError, match="baseline_lm_mean"):
        calculate_asset_risk_impact(asset_value=100, vulnerabilities=[], baseline_lm_mean=0.0)


def test_should_trigger_refresh_scenarios():
    """Verify trigger decision rules."""
    # 1. KEV event triggers
    trig, reason = should_trigger_refresh({
        "event_type": "active_kev_exploit",
        "severity": "critical",
        "entity_type": "vulnerability",
    })
    assert trig is True
    assert "vulnerability" in reason.lower()

    # 2. CVSS increased to 8.5 triggers
    trig, reason = should_trigger_refresh({
        "event_type": "vulnerability_cvss_updated",
        "severity": "high",
        "new_value": "8.5",
    })
    assert trig is True
    assert "8.5" in reason

    # 3. Asset exposure change triggers
    trig, reason = should_trigger_refresh({
        "event_type": "asset_exposure_changed",
        "severity": "medium",
        "entity_type": "asset",
    })
    assert trig is True

    # 4. Low severity info event does NOT trigger
    trig, reason = should_trigger_refresh({
        "event_type": "routine_log_sync",
        "severity": "info",
        "entity_type": "source",
    })
    assert trig is False


def test_evaluate_risk_change_hand_calculated():
    """Verify delta and percentage calculations between prior and updated metrics."""
    prev = {"eal": 100_000.0, "var_95": 250_000.0, "cvar_95": 300_000.0}
    upd = {"eal": 150_000.0, "var_95": 350_000.0, "cvar_95": 420_000.0}

    eval_res = evaluate_risk_change(previous_metrics=prev, updated_metrics=upd)
    assert eval_res["delta_eal"] == 50_000.0
    assert eval_res["pct_change_eal"] == 50.0  # +50%
    assert eval_res["delta_var_95"] == 100_000.0
    assert eval_res["delta_cvar_95"] == 120_000.0
    assert eval_res["is_significant_change"] is True


def test_evaluate_risk_change_zero_previous():
    """Verify handling when previous EAL is zero."""
    prev = {"eal": 0.0, "var_95": 0.0, "cvar_95": 0.0}
    upd = {"eal": 50_000.0, "var_95": 100_000.0, "cvar_95": 120_000.0}

    eval_res = evaluate_risk_change(previous_metrics=prev, updated_metrics=upd)
    assert eval_res["delta_eal"] == 50_000.0
    assert eval_res["pct_change_eal"] == 0.0
    assert eval_res["is_significant_change"] is True

