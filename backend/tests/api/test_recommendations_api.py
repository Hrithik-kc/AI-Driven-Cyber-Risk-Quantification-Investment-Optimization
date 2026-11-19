"""API integration tests for Remediation Recommendations endpoints (FR-28).

Covers:
- POST /api/recommendations/generate
- GET /api/recommendations
- PATCH /api/recommendations/{id}/status
- Validation, filtering, and error codes.
"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_generate_recommendations_endpoint():
    """Verify generating prioritized recommendations via API."""
    payload = {
        "budget": 50000.0,
        "persist": True,
    }
    resp = client.post("/api/recommendations/generate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "total_recommendations" in data
    assert "priority_summary" in data
    assert "recommendations" in data
    assert "disclaimer" in data


def test_list_recommendations_endpoint():
    """Verify listing recommendations with optional filters."""
    # First generate so DB has records
    client.post("/api/recommendations/generate", json={"budget": 50000.0, "persist": True})

    resp = client.get("/api/recommendations")
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "recommendations" in data

    # Filter by priority
    resp_crit = client.get("/api/recommendations?priority=Critical")
    assert resp_crit.status_code == 200
    data_crit = resp_crit.json()
    for r in data_crit["recommendations"]:
        assert r["priority"] == "Critical"


def test_update_recommendation_status_endpoint():
    """Verify updating recommendation status via PATCH."""
    gen = client.post("/api/recommendations/generate", json={"budget": 50000.0, "persist": True}).json()
    recs = gen.get("recommendations", [])
    assert len(recs) > 0
    rec_id = recs[0]["recommendation_id"]

    # Update to in_progress
    resp = client.patch(
        f"/api/recommendations/{rec_id}/status",
        json={"status": "in_progress"},
    )
    assert resp.status_code == 200
    assert resp.json()["new_status"] == "in_progress"


def test_update_recommendation_invalid_status_returns_400():
    """Verify invalid status string returns 400 Bad Request."""
    resp = client.patch(
        "/api/recommendations/REC-ANY/status",
        json={"status": "invalid_bogus_status"},
    )
    assert resp.status_code == 400
    assert "Invalid status" in resp.json()["detail"]


def test_update_recommendation_nonexistent_returns_404():
    """Verify updating nonexistent recommendation returns 404 Not Found."""
    resp = client.patch(
        "/api/recommendations/NON-EXISTENT-XYZ/status",
        json={"status": "completed"},
    )
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"]
