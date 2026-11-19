"""
Unit tests for EAL (Expected Annual Loss) pure calculation engine (FR-10).
"""

import pytest
from backend.app.engine.eal import calculate_eal


def test_calculate_eal_worked_example():
    """
    Hand-calculated case from PRD Section 7.5:
    If LEF = 0.4 incidents/year and LM = 5,000,000 INR/incident,
    EAL = 0.4 * 5,000,000 = 2,000,000 INR/year.
    """
    eal = calculate_eal(lef=0.4, lm=5_000_000.0)
    assert eal == 2_000_000.0


def test_calculate_eal_zero_cases():
    """Zero frequency or zero loss results in zero EAL."""
    assert calculate_eal(lef=0.0, lm=100_000.0) == 0.0
    assert calculate_eal(lef=0.5, lm=0.0) == 0.0


def test_calculate_eal_invalid_bounds():
    """Out of bound values raise ValueError."""
    with pytest.raises(ValueError, match="LEF must be in"):
        calculate_eal(lef=1.2, lm=10_000.0)

    with pytest.raises(ValueError, match="LEF must be in"):
        calculate_eal(lef=-0.1, lm=10_000.0)

    with pytest.raises(ValueError, match="LM must be non-negative"):
        calculate_eal(lef=0.5, lm=-1_000.0)
