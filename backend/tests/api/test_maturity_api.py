"""API integration tests for Control Maturity Assessment (FR-26).

Covers:
- POST /api/maturity/assessments
- GET /api/maturity/assessments
- GET /api/maturity/assessments/{id}
- PUT /api/maturity/assessments/{id}
- DELETE /api/maturity/assessments/{id}
- GET /api/maturity/controls/{control_id}
- GET /api/maturity/summary
- Strict separation validation and bounds checking (1-5).
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_create_and_fetch_maturity_assessment():
    """Verify creating a maturity assessment and retrieving it."""
    payload = {
        "assessment_id": "MAT-API-001",
        "control_id": "1",
        "maturity_level": 4,
        "assessor": "Lead Auditor",
        "notes": "Automated regression suite verifies firewall policies",
        "evidence_ref": "EVID-FW-TEST",
    }
    resp = client.post("/api/maturity/assessments", json=payload)
    assert resp.status_code in (200, 201)
    data = resp.json()
    assert data["assessment_id"] == "MAT-API-001"
    assert data["maturity_level"] == 4
    assert data["maturity_name"] == "Quantitatively Managed"

    # Fetch by ID
    get_resp = client.get("/api/maturity/assessments/MAT-API-001")
    assert get_resp.status_code == 200
    assert get_resp.json()["assessor"] == "Lead Auditor"


def test_create_maturity_invalid_level():
    """Level out of 1-5 range rejected with 422 (pydantic ge/le) or 400."""
    payload = {
        "control_id": "1",
        "maturity_level": 6,
        "assessor": "Test Assessor",
    }
    resp = client.post("/api/maturity/assessments", json=payload)
    assert resp.status_code in (400, 422)


def test_list_maturity_assessments():
    """Verify listing maturity assessments with filters."""
    resp = client.get("/api/maturity/assessments")
    assert resp.status_code == 200
    data = resp.json()
    assert "assessments" in data
    assert "total" in data
    assert data["total"] >= 1

    # Filter by control_id
    resp_filtered = client.get("/api/maturity/assessments?control_id=1")
    assert resp_filtered.status_code == 200
    assert all(a["control_id"] == "1" for a in resp_filtered.json()["assessments"])


def test_update_maturity_assessment():
    """Verify updating fields of an existing assessment."""
    update_payload = {
        "maturity_level": 5,
        "notes": "Continuously optimized with automated drift correction",
    }
    resp = client.put("/api/maturity/assessments/MAT-API-001", json=update_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["maturity_level"] == 5
    assert data["maturity_name"] == "Optimizing"
    assert "optimized" in data["notes"]


def test_get_control_maturity_history():
    """Verify retrieving history for a specific control."""
    resp = client.get("/api/maturity/controls/1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["control_id"] == "1"
    assert "current_maturity" in data
    assert "history" in data
    assert len(data["history"]) >= 1
    assert "disclaimer" in data


def test_get_maturity_summary():
    """Verify enterprise summary and portfolio endpoints."""
    resp = client.get("/api/maturity/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_assessed_controls"] >= 1
    assert "average_maturity" in data
    assert "distribution" in data
    assert "disclaimer" in data

    # Verify /api/maturity/portfolio alias
    port_resp = client.get("/api/maturity/portfolio")
    assert port_resp.status_code == 200
    assert port_resp.json()["total_assessed_controls"] == data["total_assessed_controls"]


def test_delete_maturity_assessment():
    """Verify deletion and subsequent 404."""
    del_resp = client.delete("/api/maturity/assessments/MAT-API-001")
    assert del_resp.status_code == 200

    # Ensure it is gone
    get_resp = client.get("/api/maturity/assessments/MAT-API-001")
    assert get_resp.status_code == 404

