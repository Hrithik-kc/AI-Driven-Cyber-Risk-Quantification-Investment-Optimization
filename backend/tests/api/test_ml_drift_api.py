"""API integration tests for ML Model Drift Monitoring (FR-24)."""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_ml_drift_evaluate_endpoint():
    """Test triggering a drift evaluation via API."""
    payload = {
        "features_data": [
            {"cvss_score": 7.5, "is_kev": 1, "age_in_days": 45},
            {"cvss_score": 8.0, "is_kev": 0, "age_in_days": 120},
            {"cvss_score": 9.2, "is_kev": 1, "age_in_days": 200},
            {"cvss_score": 6.1, "is_kev": 0, "age_in_days": 15},
        ] * 10,
        "notes": "Automated API drift test batch",
    }
    resp = client.post("/api/ml/drift/evaluate", json=payload)
    assert resp.status_code == 201
    data = resp.json()

    assert "evaluation_id" in data
    assert data["status"] in ("stable", "warning", "critical")
    assert "max_psi" in data
    assert "feature_drifts" in data
    assert "recommendation" in data


def test_ml_drift_status_endpoint():
    """Test retrieving current model drift status."""
    resp = client.get("/api/ml/drift/status")
    assert resp.status_code == 200
    data = resp.json()

    assert "model_name" in data
    assert "status" in data
    assert "max_psi" in data


def test_ml_drift_history_endpoint():
    """Test retrieving drift evaluation history."""
    resp = client.get("/api/ml/drift/history?limit=10")
    assert resp.status_code == 200
    data = resp.json()

    assert "history" in data
    assert isinstance(data["history"], list)
    assert len(data["history"]) >= 1


def test_ml_drift_summary_endpoint():
    """Test retrieving drift summary statistics."""
    resp = client.get("/api/ml/drift/summary")
    assert resp.status_code == 200
    data = resp.json()

    assert "total_evaluations" in data
    assert data["total_evaluations"] >= 1
    assert "current_status" in data
    assert "status_distribution" in data
    assert "stable" in data["status_distribution"]

