"""API tests for Scenario Builder (FR-12)."""

import uuid
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_scenarios_what_if_simulation():
    """Verify what-if simulation calculation via API."""
    payload = {
        "scenario_name": "Test Zero Trust Pilot",
        "lef": 0.25,
        "lm_mean": 600_000.0,
        "lm_std": 1.2,
        "control_ids_enabled": ["ctrl-mfa", "ctrl-edr"],
        "budget": 150_000.0,
        "parameter_overrides": {
            "frequency_multiplier": 1.1
        },
        "iterations": 2_000,
    }
    resp = client.post("/api/scenarios/what-if", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["scenario_name"] == "Test Zero Trust Pilot"
    assert "baseline_metrics" in data
    assert "scenario_metrics" in data
    assert "risk_deltas" in data
    assert "financial_analysis" in data
    assert data["financial_analysis"]["budget_status"] == "within_budget"


def test_scenarios_save_and_retrieve_crud():
    """Verify saving a scenario, retrieving it, and listing saved scenarios."""
    sc_name = f"Test Scenario {uuid.uuid4().hex[:6]}"
    payload = {
        "name": sc_name,
        "description": "API Integration Test Scenario",
        "lef": 0.2,
        "lm_mean": 400_000.0,
        "lm_std": 1.0,
        "control_ids_enabled": ["ctrl-mfa"],
        "budget": 80_000.0,
        "parameter_overrides": {"custom_lef": 0.12},
        "iterations": 2_000,
    }

    # 1. Save
    save_resp = client.post("/api/scenarios/save", json=payload)
    assert save_resp.status_code == 201
    saved = save_resp.json()
    sc_id = saved["id"]
    assert saved["name"] == sc_name
    assert "simulation_results" in saved
    assert saved["simulation_results"]["risk_deltas"]["delta_eal"] > 0

    # 2. List
    list_resp = client.get("/api/scenarios")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert any(s["id"] == sc_id for s in list_data["scenarios"])

    # 3. Get single
    get_resp = client.get(f"/api/scenarios/{sc_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == sc_id

    # 4. Delete
    del_resp = client.delete(f"/api/scenarios/{sc_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"

    # 5. Verify 404 after deletion
    del_check = client.get(f"/api/scenarios/{sc_id}")
    assert del_check.status_code == 404


def test_scenarios_stress_test_compatibility():
    """Verify /api/scenarios/simulate handles stress testing scenarios."""
    stress_payload = {
        "scenarios": [
            {
                "scenario_type": "increased_threat_frequency",
                "name": "Ransomware Surge",
                "frequency_multiplier": 1.5,
                "severity_multiplier": 1.2,
            }
        ],
        "iterations": 1_000,
    }
    resp = client.post("/api/scenarios/simulate", json=stress_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "scenarios" in data
    assert len(data["scenarios"]) == 1
    assert data["scenarios"][0]["name"] == "Ransomware Surge"
