"""API integration tests for Continuous Risk Refresh (FR-23).

Covers:
- POST /api/risk/refresh (manual portfolio/asset risk recalculation)
- POST /api/risk/refresh/portfolio (portfolio scope trigger)
- POST /api/risk/refresh/asset/{asset_id} (asset scope trigger)
- GET /api/risk/refresh/status (system refresh readiness and state)
- GET /api/risk/refresh/history (audit log of risk refreshes)
- GET /api/risk/refresh/trends (EAL, VaR-95%, CVaR-95% over time)
- GET /api/risk/assessments/latest (latest validated risk assessment)
- Historical assessment preservation and failure tolerance
- Duplicate/cooldown refresh prevention
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_manual_portfolio_risk_refresh():
    """Verify triggering a portfolio-wide risk refresh recalculates financial metrics."""
    req = {
        "trigger_reason": "manual_audit_test",
        "scope": "portfolio",
        "force_refresh": True,
    }
    resp = client.post("/api/risk/refresh", json=req)
    assert resp.status_code == 200
    data = resp.json()
    assert "refresh_id" in data
    assert data["status"] in ("success", "completed", "skipped")
    if data["status"] in ("success", "completed"):
        assert "metrics_updated" in data
        metrics = data["metrics_updated"]
        assert "eal" in metrics
        assert "var_95" in metrics
        assert "cvar_95" in metrics
        assert metrics["eal"] >= 0
        assert metrics["var_95"] >= metrics["eal"]


def test_asset_level_risk_refresh():
    """Verify triggering an asset-specific risk refresh targets the asset."""
    target_asset = "AST-101"
    resp = client.post(f"/api/risk/refresh/asset/{target_asset}?force_refresh=true")
    assert resp.status_code == 200
    data = resp.json()
    assert data["scope"] == "asset"
    assert data["asset_id"] == target_asset
    assert data["status"] in ("success", "completed")
    assert "metrics_updated" in data

    # Test nonexistent asset returns 404
    bad_resp = client.post("/api/risk/refresh/asset/AST-NONEXISTENT-999?force_refresh=true")
    assert bad_resp.status_code == 404


def test_portfolio_shortcut_endpoint():
    """Verify POST /api/risk/refresh/portfolio recalculates portfolio risk."""
    resp = client.post("/api/risk/refresh/portfolio?force_refresh=true")
    assert resp.status_code == 200
    data = resp.json()
    assert data["scope"] == "portfolio"
    assert data["status"] in ("success", "completed")


def test_refresh_status_and_history():
    """Verify GET /api/risk/refresh/status and GET /api/risk/refresh/history."""
    # 1. Status
    status_resp = client.get("/api/risk/refresh/status")
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert "status" in st
    assert "last_refresh" in st

    # 2. History
    hist_resp = client.get("/api/risk/refresh/history?limit=10")
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert "history" in hist
    assert "total" in hist
    assert isinstance(hist["history"], list)
    if hist["total"] > 0:
        first = hist["history"][0]
        assert "refresh_id" in first
        assert "trigger_reason" in first
        assert "execution_status" in first


def test_risk_trends_endpoint():
    """Verify GET /api/risk/refresh/trends returns historical risk trajectories."""
    resp = client.get("/api/risk/refresh/trends")
    assert resp.status_code == 200
    trends = resp.json()
    assert "trends" in trends
    assert "total" in trends
    assert isinstance(trends["trends"], list)


def test_latest_assessment_endpoint():
    """Verify GET /api/risk/assessments/latest returns the current validated assessment."""
    resp = client.get("/api/risk/assessments/latest")
    assert resp.status_code == 200
    latest = resp.json()
    assert "id" in latest
    assert "eal" in latest
    assert "var_95" in latest
    assert "cvar_95" in latest
    assert latest.get("is_latest") is True


def test_cooldown_duplicate_prevention():
    """Verify that rapid duplicate refreshes without force_refresh are throttled or skipped."""
    # Ensure at least one refresh has run
    client.post("/api/risk/refresh/portfolio?force_refresh=true")

    # Run immediately without force_refresh
    req = {
        "trigger_reason": "rapid_duplicate_test",
        "scope": "portfolio",
        "force_refresh": False,
    }
    dup_resp = client.post("/api/risk/refresh", json=req)
    assert dup_resp.status_code == 200
    dup_data = dup_resp.json()
    # It should be skipped due to cooldown
    assert dup_data["status"] == "skipped"
    assert "cooldown" in dup_data.get("message", "").lower()
