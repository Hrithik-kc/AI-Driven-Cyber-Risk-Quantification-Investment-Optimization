"""
Integration tests for FR-27 Stress Testing Suite API endpoints.

Covers:
- Success responses (direct inputs, assessment_id reference)
- All 5 standard stress scenarios
- Custom scenarios & multipliers
- Reproducibility with fixed seed
- Validation errors (422, 400)
- Resource not found (404)
- Zero baseline handling
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import SessionLocal, init_db
from backend.app.models import Assessment, Control

client = TestClient(app)


@pytest.fixture(autouse=True, scope="module")
def setup_stress_test_db():
    """Ensure clean database with seed assessment and controls."""
    init_db()
    db = SessionLocal()
    try:
        # Clear existing assessments and seed a known one
        db.query(Assessment).delete()
        assessment = Assessment(
            lef=0.30,
            lm_mean=50_000.0,
            lm_std=1.0,
            eal=15_000.0,
            var_95=60_000.0,
            cvar_95=85_000.0,
        )
        db.add(assessment)

        if db.query(Control).count() == 0:
            c1 = Control(name="WAF", cost=15_000, effectiveness=0.30)
            c2 = Control(name="EDR", cost=25_000, effectiveness=0.25)
            db.add_all([c1, c2])

        db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Success Tests
# ---------------------------------------------------------------------------

def test_run_stress_tests_direct_inputs_all_default_scenarios():
    """POST /api/stress-tests/run with direct inputs executes all 5 PRD scenarios."""
    payload = {
        "lef": 0.40,
        "lm_mean": 60_000.0,
        "lm_std": 1.0,
        "controls": [
            {"id": 101, "name": "App Firewall", "effectiveness": 0.25, "target": "frequency"},
            {"id": 102, "name": "Endpoint Sensor", "effectiveness": 0.20, "target": "frequency"},
        ],
        "iterations": 1_000,
        "seed": 42,
    }

    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert "baseline_metrics" in data
    assert data["baseline_metrics"]["eal"] > 0
    assert data["baseline_metrics"]["var_95"] > 0
    assert data["baseline_metrics"]["cvar_95"] > 0

    assert "scenarios" in data
    assert len(data["scenarios"]) == 5

    scenario_types = [s["scenario_type"] for s in data["scenarios"]]
    assert "increased_threat_frequency" in scenario_types
    assert "reduced_control_effectiveness" in scenario_types
    assert "increased_loss_severity" in scenario_types
    assert "combined_stress" in scenario_types
    assert "control_failure" in scenario_types

    # Verify metrics structure inside each scenario
    for sc in data["scenarios"]:
        assert "stressed_metrics" in sc
        assert "absolute_changes" in sc
        assert "percentage_changes" in sc
        assert "applied_parameters" in sc
        assert "delta_eal" in sc["absolute_changes"]
        assert "pct_change_eal" in sc["percentage_changes"]

    # Summary
    assert "summary" in data
    assert data["summary"]["total_scenarios_evaluated"] == 5
    assert data["summary"]["worst_case_scenario"]["scenario_type"] == "combined_stress"


def test_run_stress_tests_with_assessment_id():
    """POST /api/stress-tests/run resolves baseline from assessment in DB."""
    payload = {
        "assessment_id": 1,
        "iterations": 1_000,
        "seed": 42,
    }

    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert data["baseline_metrics"]["nominal_lef"] == 0.30
    assert data["baseline_metrics"]["nominal_lm_mean"] == 50_000.0
    assert len(data["scenarios"]) == 5


def test_run_stress_tests_custom_single_scenario():
    """POST /api/stress-tests/run with one scenario executes only that scenario."""
    payload = {
        "lef": 0.25,
        "lm_mean": 40_000.0,
        "lm_std": 1.0,
        "scenarios": [
            {
                "scenario_type": "increased_threat_frequency",
                "name": "Custom 3x Threat Surge",
                "frequency_multiplier": 3.0,
            }
        ],
        "iterations": 1_000,
        "seed": 99,
    }

    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert len(data["scenarios"]) == 1
    sc = data["scenarios"][0]
    assert sc["scenario_type"] == "increased_threat_frequency"
    assert sc["name"] == "Custom 3x Threat Surge"
    assert sc["applied_parameters"]["frequency_multiplier"] == 3.0
    assert sc["percentage_changes"]["pct_change_eal"] > 0


def test_stress_reproducibility():
    """Identical requests with the same seed produce identical responses."""
    payload = {
        "lef": 0.30,
        "lm_mean": 50_000.0,
        "lm_std": 1.0,
        "iterations": 1_000,
        "seed": 777,
    }

    res1 = client.post("/api/stress-tests/run", json=payload)
    res2 = client.post("/api/stress-tests/run", json=payload)

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res1.json() == res2.json()


def test_run_stress_tests_alias_endpoint():
    """POST /api/scenarios/simulate operates as an alias for /api/stress-tests/run."""
    payload = {
        "lef": 0.20,
        "lm_mean": 30_000.0,
        "iterations": 500,
        "seed": 42,
    }

    res = client.post("/api/scenarios/simulate", json=payload)
    assert res.status_code == 200
    assert len(res.json()["scenarios"]) == 5


# ---------------------------------------------------------------------------
# Error Handling & Validation Tests
# ---------------------------------------------------------------------------

def test_missing_assessment_returns_404():
    """Non-existent assessment ID returns 404 Not Found."""
    payload = {"assessment_id": 999999}
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


def test_unsupported_scenario_type_returns_400():
    """Invalid scenario type returns 400 Bad Request."""
    payload = {
        "lef": 0.30,
        "lm_mean": 50_000.0,
        "scenarios": [{"scenario_type": "invalid_scenario_xyz"}],
    }
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 400
    assert "unsupported scenario type" in res.json()["detail"].lower()


def test_invalid_multiplier_returns_400_or_422():
    """Negative multipliers return 422 or 400 validation error."""
    payload = {
        "lef": 0.30,
        "lm_mean": 50_000.0,
        "scenarios": [
            {
                "scenario_type": "increased_threat_frequency",
                "frequency_multiplier": -2.0,
            }
        ],
    }
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code in (400, 422)


def test_out_of_bounds_lef_returns_422():
    """LEF > 1.0 or < 0.0 in request body returns 422."""
    payload = {
        "lef": 1.5,
        "lm_mean": 50_000.0,
    }
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 422


def test_negative_lm_mean_returns_422():
    """Negative LM mean returns 422."""
    payload = {
        "lef": 0.3,
        "lm_mean": -100.0,
    }
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 422


def test_zero_baseline_handling():
    """LEF of 0.0 results in 0 baseline EAL without division errors."""
    payload = {
        "lef": 0.0,
        "lm_mean": 50_000.0,
        "iterations": 500,
        "seed": 42,
    }
    res = client.post("/api/stress-tests/run", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["baseline_metrics"]["eal"] == 0.0
    for s in data["scenarios"]:
        assert s["percentage_changes"]["pct_change_eal"] == 0.0

