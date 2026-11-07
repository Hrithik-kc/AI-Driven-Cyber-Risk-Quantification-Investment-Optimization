"""Hand-calculated test cases for ROSI and ROI calculation (FR-20, Section 5.8).

Tests:
- Positive ROSI when loss reduction exceeds investment.
- Negative ROSI when investment exceeds loss reduction.
- Zero cost handling (returns undefined + explanation).
- Exact math verification.
"""

import pytest
from backend.app.engine.roi import calculate_roi, calculate_rosi


def test_rosi_positive_hand_calculated():
    """Hand-calculated: EAL reduction = 1,000,000, Cost = 200,000.

    Net benefit = 800,000.
    ROSI = 800,000 / 200,000 = 4.0 (400.0%).
    """
    res = calculate_rosi(estimated_eal_reduction=1000000.0, annualized_control_cost=200000.0)
    assert res["is_defined"] is True
    assert res["rosi"] == pytest.approx(4.0, abs=1e-4)
    assert res["rosi_percentage"] == pytest.approx(400.0, abs=1e-2)
    assert res["avoided_loss"] == 1000000.0
    assert res["control_cost"] == 200000.0


def test_rosi_negative_hand_calculated():
    """Hand-calculated: EAL reduction = 50,000, Cost = 100,000.

    Net benefit = -50,000.
    ROSI = -50,000 / 100,000 = -0.5 (-50.0%).
    """
    res = calculate_rosi(estimated_eal_reduction=50000.0, annualized_control_cost=100000.0)
    assert res["is_defined"] is True
    assert res["rosi"] == pytest.approx(-0.5, abs=1e-4)
    assert res["rosi_percentage"] == pytest.approx(-50.0, abs=1e-2)


def test_rosi_zero_cost_handling():
    """Skill requirement: Zero cost must return undefined + explain."""
    res = calculate_rosi(estimated_eal_reduction=500000.0, annualized_control_cost=0.0)
    assert res["is_defined"] is False
    assert res["rosi"] == 0.0
    assert "undefined" in res["explanation"].lower()


def test_roi_alias():
    """calculate_roi produces identical results to calculate_rosi."""
    res = calculate_roi(annual_loss_reduction=300000.0, annualized_cost=150000.0)
    assert res["is_defined"] is True
    assert res["rosi"] == pytest.approx(1.0, abs=1e-4)
    assert res["rosi_percentage"] == pytest.approx(100.0, abs=1e-2)
