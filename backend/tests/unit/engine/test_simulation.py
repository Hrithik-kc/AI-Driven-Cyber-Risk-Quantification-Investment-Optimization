"""
Unit tests for Monte Carlo Frequency-Severity Simulation & Tail Risk (FR-11).

Tests follow AGENTS.md rules:
- Hand-calculated expected values.
- Edge cases: zero LEF, zero loss, invalid ranges, extreme values.
- Deterministic behavior with fixed seeds.
- Statistical verification: VaR-95 <= CVaR-95 and CVaR >= EAL.
"""

import pytest
import numpy as np
from backend.app.engine.simulation import run_monte_carlo, compute_loss_exceedance_curve


def test_monte_carlo_zero_frequency():
    """When LEF is 0.0, no loss events occur, so EAL, VaR, CVaR must all be 0.0."""
    res = run_monte_carlo(lef=0.0, lm_mean=100_000.0, lm_std=1.0, iterations=1000, seed=42)
    assert res["eal"] == 0.0
    assert res["var_95"] == 0.0
    assert res["cvar_95"] == 0.0
    assert res["iterations"] == 1000
    assert np.all(res["annual_losses"] == 0.0)


def test_monte_carlo_deterministic_seed():
    """Identical seed and parameters must produce bit-for-bit identical results."""
    run1 = run_monte_carlo(lef=0.3, lm_mean=500_000.0, lm_std=0.8, iterations=5000, seed=1234)
    run2 = run_monte_carlo(lef=0.3, lm_mean=500_000.0, lm_std=0.8, iterations=5000, seed=1234)

    assert run1["eal"] == run2["eal"]
    assert run1["var_95"] == run2["var_95"]
    assert run1["cvar_95"] == run2["cvar_95"]
    np.testing.assert_array_equal(run1["annual_losses"], run2["annual_losses"])


def test_monte_carlo_tail_risk_relationship():
    """For any non-trivial loss distribution, CVaR-95 >= VaR-95 >= 0 and CVaR >= EAL."""
    res = run_monte_carlo(lef=0.5, lm_mean=1_000_000.0, lm_std=1.2, iterations=10_000, seed=42)

    assert res["var_95"] >= 0.0
    assert res["cvar_95"] >= res["var_95"], "CVaR (expected shortfall) must be >= VaR"
    assert res["cvar_95"] >= res["eal"], "Tail risk CVaR must exceed average EAL"


def test_monte_carlo_invalid_parameters():
    """Verify bounds checking and input validation."""
    with pytest.raises(ValueError, match="LEF must be in"):
        run_monte_carlo(lef=-0.1, lm_mean=100_000.0, lm_std=1.0)

    with pytest.raises(ValueError, match="LEF must be in"):
        run_monte_carlo(lef=1.1, lm_mean=100_000.0, lm_std=1.0)

    with pytest.raises(ValueError, match="LM mean must be > 0"):
        run_monte_carlo(lef=0.5, lm_mean=0.0, lm_std=1.0)

    with pytest.raises(ValueError, match="LM std must be >= 0"):
        run_monte_carlo(lef=0.5, lm_mean=100_000.0, lm_std=-0.5)

    with pytest.raises(ValueError, match="Iterations must be > 0"):
        run_monte_carlo(lef=0.5, lm_mean=100_000.0, lm_std=1.0, iterations=0)


def test_loss_exceedance_curve_empty():
    """Empty losses input should yield empty curve."""
    assert compute_loss_exceedance_curve([]) == []


def test_loss_exceedance_curve_all_zeros():
    """When all losses are zero, curve reflects 0 loss."""
    curve = compute_loss_exceedance_curve([0.0, 0.0, 0.0])
    assert len(curve) >= 1
    assert curve[0]["loss"] == 0.0
    assert curve[0]["exceedance_probability"] == 0.0


def test_loss_exceedance_curve_monotonicity():
    """Points must be sorted by loss ascending and exceedance probability descending."""
    sim = run_monte_carlo(lef=0.4, lm_mean=2_000_000.0, lm_std=1.0, iterations=5000, seed=42)
    curve = compute_loss_exceedance_curve(sim["annual_losses"], num_points=50)

    assert len(curve) > 10
    prev_loss = -1.0
    prev_prob = 1.01

    for pt in curve:
        loss = pt["loss"]
        prob = pt["exceedance_probability"]
        assert 0.0 <= prob <= 1.0, f"Probability {prob} out of bounds"
        assert loss >= prev_loss, f"Loss {loss} not non-decreasing (prev: {prev_loss})"
        assert prob <= prev_prob + 1e-6, f"Prob {prob} not non-increasing (prev: {prev_prob})"
        prev_loss = loss
        prev_prob = prob


def test_loss_exceedance_curve_var95_alignment():
    """The 5% exceedance point should align with the 95th percentile (VaR-95%)."""
    sim = run_monte_carlo(lef=0.5, lm_mean=1_000_000.0, lm_std=1.0, iterations=10_000, seed=123)
    curve = compute_loss_exceedance_curve(sim["annual_losses"])

    var_point = next((pt for pt in curve if abs(pt["exceedance_probability"] - 0.05) < 1e-4), None)
    assert var_point is not None, "Point for 0.05 exceedance probability must exist"
    # The loss at 0.05 exceedance probability should match VaR-95 within rounding
    assert abs(var_point["loss"] - sim["var_95"]) < 2.0

