"""
Unit tests for the Stress Testing Service (DB orchestration + engine coordination).
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import Assessment, Control
from backend.app.services.stress_testing_service import execute_stress_tests


@pytest.fixture
def in_memory_db():
    """Create a temporary in-memory SQLite database session for unit testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()

    # Seed an assessment
    assessment = Assessment(
        lef=0.35,
        lm_mean=60_000.0,
        lm_std=1.2,
        eal=21_000.0,
        var_95=85_000.0,
        cvar_95=120_000.0,
    )
    db.add(assessment)

    # Seed controls
    c1 = Control(name="Test WAF", cost=10_000.0, effectiveness=0.25)
    c2 = Control(name="Test EDR", cost=15_000.0, effectiveness=0.30)
    db.add_all([c1, c2])
    db.commit()

    yield db
    db.close()


def test_execute_stress_tests_direct_inputs():
    """Direct inputs execute without requiring database."""
    res = execute_stress_tests(
        lef=0.40,
        lm_mean=50_000.0,
        lm_std=1.0,
        controls=[{"id": 1, "name": "WAF", "effectiveness": 0.20}],
        iterations=1_000,
        seed=42,
    )

    assert "baseline_metrics" in res
    assert res["baseline_metrics"]["nominal_lef"] == 0.40
    assert len(res["scenarios"]) == 5
    assert res["summary"]["total_scenarios_evaluated"] == 5


def test_execute_stress_tests_with_assessment_id(in_memory_db):
    """Loads baseline parameters from the specified assessment record."""
    res = execute_stress_tests(
        db=in_memory_db,
        assessment_id=1,
        iterations=1_000,
        seed=42,
    )

    assert res["baseline_metrics"]["nominal_lef"] == 0.35
    assert res["baseline_metrics"]["nominal_lm_mean"] == 60_000.0
    assert len(res["scenarios"]) == 5


def test_execute_stress_tests_missing_assessment_raises(in_memory_db):
    """Requesting non-existent assessment ID raises LookupError."""
    with pytest.raises(LookupError, match="Assessment with ID 999 not found"):
        execute_stress_tests(db=in_memory_db, assessment_id=999)


def test_execute_stress_tests_no_inputs_and_no_db_raises():
    """Missing parameters with no DB raises ValueError."""
    with pytest.raises(ValueError, match="Both 'lef' and 'lm_mean' must be supplied"):
        execute_stress_tests(db=None, lef=None, lm_mean=None)


def test_execute_stress_tests_custom_scenarios():
    """Execute only a subset of requested scenarios with custom parameters."""
    custom_scenarios = [
        {
            "scenario_type": "increased_threat_frequency",
            "name": "Triple Threat Frequency",
            "frequency_multiplier": 3.0,
        },
        {
            "scenario_type": "increased_loss_severity",
            "name": "Severe Severity Spike",
            "severity_multiplier": 2.5,
        },
    ]

    res = execute_stress_tests(
        lef=0.20,
        lm_mean=30_000.0,
        lm_std=1.0,
        scenarios=custom_scenarios,
        iterations=1_000,
        seed=100,
    )

    assert len(res["scenarios"]) == 2
    assert res["scenarios"][0]["name"] == "Triple Threat Frequency"
    assert res["scenarios"][0]["applied_parameters"]["frequency_multiplier"] == 3.0
    assert res["scenarios"][1]["name"] == "Severe Severity Spike"
    assert res["scenarios"][1]["applied_parameters"]["severity_multiplier"] == 2.5


def test_execute_stress_tests_invalid_scenario_type():
    """Unsupported scenario type raises ValueError."""
    bad_scenarios = [{"scenario_type": "quantum_catastrophe"}]
    with pytest.raises(ValueError, match="Unsupported scenario type 'quantum_catastrophe'"):
        execute_stress_tests(
            lef=0.2, lm_mean=10_000, scenarios=bad_scenarios
        )


def test_execute_stress_tests_invalid_multiplier():
    """Non-positive frequency multiplier raises ValueError."""
    bad_scenarios = [
        {"scenario_type": "increased_threat_frequency", "frequency_multiplier": -0.5}
    ]
    with pytest.raises(ValueError, match="frequency_multiplier must be > 0"):
        execute_stress_tests(
            lef=0.2, lm_mean=10_000, scenarios=bad_scenarios
        )

