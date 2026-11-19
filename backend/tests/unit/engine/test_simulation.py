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
from backend.app.engine.simulation import run_monte_carlo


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
