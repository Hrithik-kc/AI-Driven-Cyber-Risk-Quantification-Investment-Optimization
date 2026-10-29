"""
Integration tests for ML LEF Prediction Endpoints (FR-08, FR-09).
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_get_model_info():
    """Verify GET /api/ml/model-info returns metadata, metrics, and PRD disclaimer."""
    response = client.get("/api/ml/model-info")
    assert response.status_code == 200
    data = response.json()

    assert data["model_name"] == "Vulnerability-LEF-RandomForestRegressor"
    assert data["version"] == "1.0.0-rf"
    assert data["features"] == ["cvss_score", "is_kev", "age_in_days"]
    assert "metrics" in data
    assert "r2" in data["metrics"]
    assert "mae" in data["metrics"]
    assert "feature_importances" in data
    assert "disclaimer" in data
    assert "decision-support" in data["disclaimer"].lower()


def test_predict_single_vulnerability_critical():
    """Verify POST /api/ml/predict returns high/critical LEF for severe KEV vulnerability."""
    payload = {
        "cve_id": "CVE-2024-21413",
        "cvss_score": 9.8,
        "is_kev": True,
        "age_in_days": 45,
    }
    response = client.post("/api/ml/predict", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["cve_id"] == "CVE-2024-21413"
    assert data["cvss_score"] == 9.8
    assert data["is_kev"] is True
    assert 0.0 <= data["predicted_lef"] <= 1.0
    assert data["predicted_lef"] >= 0.70  # Should be critical
    assert data["risk_level"] == "Critical"
    assert "risk_drivers" in data
    assert "cvss_driver" in data["risk_drivers"]
    assert "kev_driver" in data["risk_drivers"]
    assert data["risk_drivers"]["kev_driver"]["is_exploited"] is True


def test_predict_single_vulnerability_low():
    """Verify POST /api/ml/predict returns low LEF for minor non-KEV vulnerability."""
    payload = {
        "cve_id": "CVE-2024-0001",
        "cvss_score": 2.0,
        "is_kev": False,
        "age_in_days": 10,
    }
    response = client.post("/api/ml/predict", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["cve_id"] == "CVE-2024-0001"
    assert data["risk_level"] == "Low"
    assert data["predicted_lef"] < 0.35


def test_predict_validation_errors():
    """Verify validation errors (422) for out-of-range CVSS and negative ages."""
    # Out of range CVSS (> 10.0)
    res_high = client.post("/api/ml/predict", json={"cvss_score": 12.0})
    assert res_high.status_code == 422

    # Negative CVSS (< 0.0)
    res_neg = client.post("/api/ml/predict", json={"cvss_score": -2.0})
    assert res_neg.status_code == 422

    # Negative age
    res_age = client.post("/api/ml/predict", json={"cvss_score": 7.0, "age_in_days": -10})
    assert res_age.status_code == 422


def test_predict_batch_vulnerabilities():
    """Verify POST /api/ml/predict-batch calculates individual findings and portfolio summary."""
    payload = {
        "findings": [
            {"cve_id": "CVE-2024-1001", "cvss_score": 9.5, "is_kev": True, "age_in_days": 20},
            {"cve_id": "CVE-2024-1002", "cvss_score": 6.0, "is_kev": False, "age_in_days": 100},
            {"cve_id": "CVE-2024-1003", "cvss_score": 3.0, "is_kev": False, "age_in_days": 300},
        ]
    }
    response = client.post("/api/ml/predict-batch", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert len(data["predictions"]) == 3
    summary = data["summary"]
    assert summary["count"] == 3
    assert summary["mean_lef"] > 0.0
    assert summary["max_lef"] >= summary["mean_lef"]
    assert summary["critical_count"] + summary["high_count"] + summary["medium_count"] + summary["low_count"] == 3
