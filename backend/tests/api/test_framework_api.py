"""API integration tests for NIST CSF 2.0 Governance and Framework Mapping (FR-31).

Covers:
- GET /api/framework/nist-csf-2
- GET /api/framework/mappings
- POST /api/framework/mappings
- GET /api/framework/coverage
- GET /api/framework/gaps
- GET /api/framework/summary
- Input validation and compliance disclaimers.
"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_get_taxonomy_endpoint():
    """Verify retrieving NIST CSF 2.0 taxonomy via API."""
    resp = client.get("/api/framework/nist-csf-2")
    assert resp.status_code == 200
    data = resp.json()
    assert data["framework_id"] == "NIST_CSF_2_0"
    assert "GV" in data["functions"]
    assert "PR" in data["functions"]


def test_list_mappings_endpoint():
    """Verify listing control mappings via API."""
    resp = client.get("/api/framework/mappings")
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "mappings" in data
    assert data["total"] >= 1


def test_create_mapping_endpoint_valid():
    """Verify creating a valid framework mapping via POST."""
    payload = {
        "mapping_id": "MAP-API-TEST",
        "framework_control_or_outcome": "PR.DS-10",
        "control_id": "CTRL-BACKUP",
        "evidence_ref": "EVID-BACKUP-TEST",
        "mapping_rationale": "Immutable snapshots protect data availability",
        "review_status": "mapped",
        "implementation_status": "implemented",
    }
    resp = client.post("/api/framework/mappings", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["mapping_id"] == "MAP-API-TEST"
    assert data["function_id"] == "PR"
    assert data["category_id"] == "PR.DS"


def test_create_mapping_endpoint_invalid_outcome_returns_400():
    """Verify invalid NIST outcome returns 400 Bad Request."""
    payload = {
        "framework_control_or_outcome": "INVALID.OUTCOME.CODE",
        "control_id": "CTRL-MFA",
    }
    resp = client.post("/api/framework/mappings", json=payload)
    assert resp.status_code == 400
    assert "not a recognized NIST CSF 2.0" in resp.json()["detail"]


def test_get_coverage_endpoint():
    """Verify calculating coverage percentages via API."""
    resp = client.get("/api/framework/coverage")
    assert resp.status_code == 200
    data = resp.json()
    assert data["framework_id"] == "NIST_CSF_2_0"
    assert "overall_coverage_pct" in data
    assert "functions" in data
    assert "disclaimer" in data


def test_get_gaps_endpoint():
    """Verify retrieving governance gaps and unmapped controls via API."""
    resp = client.get("/api/framework/gaps")
    assert resp.status_code == 200
    data = resp.json()
    assert "gaps" in data
    assert "unmapped_controls" in data
    assert "disclaimer" in data


def test_get_summary_endpoint():
    """Verify retrieving executive governance summary via API."""
    resp = client.get("/api/framework/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["framework_id"] == "NIST_CSF_2_0"
    assert "functions_overview" in data
    assert "critical_and_high_gaps" in data
    assert "disclaimer" in data
