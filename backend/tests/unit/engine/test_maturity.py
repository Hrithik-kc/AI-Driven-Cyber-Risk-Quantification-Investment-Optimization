"""Unit tests for Control Maturity Engine (FR-26).

Verifies CMMI/NIST 1-5 scale, profile aggregation, and strict separation
from effectiveness percentages.
"""

import pytest
from backend.app.engine.maturity import (
    MATURITY_SCALE,
    MATURITY_DISCLAIMER,
    validate_maturity_level,
    compute_maturity_profile,
)


def test_cmmi_scale_definitions():
    """All 5 levels (1 to 5) must be defined with names, descriptions, and NIST tiers."""
    assert len(MATURITY_SCALE) == 5
    for level in range(1, 6):
        definition = MATURITY_SCALE[level]
        assert "name" in definition
        assert "nist_tier_equivalent" in definition
        assert len(definition["description"]) > 10


def test_validate_maturity_level_valid():
    """Levels 1 through 5 are accepted."""
    for level in range(1, 6):
        assert validate_maturity_level(level) == level


def test_validate_maturity_level_invalid():
    """Levels outside 1-5 must raise ValueError."""
    for invalid in [0, -1, 6, 10]:
        with pytest.raises(ValueError, match="Maturity level must be an integer between 1 and 5"):
            validate_maturity_level(invalid)


def test_compute_maturity_profile():
    """Profile metrics: distribution, average, coverage, lagging and mature counts."""
    assessments = [
        {"control_id": "1", "maturity_level": 4},
        {"control_id": "2", "maturity_level": 4},
        {"control_id": "3", "maturity_level": 3},
        {"control_id": "4", "maturity_level": 2},
        {"control_id": "5", "maturity_level": 1},
    ]

    profile = compute_maturity_profile(assessments, total_controls_count=10)
    assert profile["total_assessed_controls"] == 5
    assert profile["total_catalog_controls"] == 10
    assert profile["coverage_pct"] == 50.0
    # Average: (4 + 4 + 3 + 2 + 1) / 5 = 2.8
    assert profile["average_maturity"] == pytest.approx(2.8, abs=0.01)
    assert profile["distribution"] == {1: 1, 2: 1, 3: 1, 4: 2, 5: 0}
    assert profile["lagging_controls_count"] == 2  # levels 1 & 2
    assert profile["mature_controls_count"] == 2   # levels 4 & 5
    assert profile["disclaimer"] == MATURITY_DISCLAIMER


def test_compute_maturity_profile_empty():
    """Empty assessments return zeroed profile."""
    profile = compute_maturity_profile([], total_controls_count=5)
    assert profile["total_assessed_controls"] == 0
    assert profile["total_catalog_controls"] == 5
    assert profile["coverage_pct"] == 0.0
    assert profile["average_maturity"] == 0.0
    assert profile["lagging_controls_count"] == 0
    assert profile["mature_controls_count"] == 0


def test_strict_separation_rule_documented():
    """Verify that disclaimer explicitly notes separation from quantitative effectiveness."""
    assert "effectiveness" in MATURITY_DISCLAIMER.lower()
    assert "strictly distinct" in MATURITY_DISCLAIMER.lower()
