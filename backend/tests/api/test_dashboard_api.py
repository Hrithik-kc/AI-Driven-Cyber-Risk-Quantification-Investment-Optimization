"""API integration tests for Executive and Technical Dashboards (FR-29 & FR-30).

Covers:
- GET /api/dashboard/executive (metrics, ROSI, spend, risk reduction, handling)
- GET /api/dashboard/technical (pagination, telemetry, freshness, assumptions)
- GET /api/dashboard (combined overview)
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_executive_dashboard_endpoint():
    """Verify executive dashboard returns structured risk metrics from actual DB records."""
    resp = client.get("/api/dashboard/executive")
    assert resp.status_code == 200
    data = resp.json()
    assert "metrics" in data
    assert "timestamp" in data
    assert "status" in data

    metrics = data["metrics"]
    assert "baseline_eal" in metrics
    assert "residual_eal" in metrics
    assert "var_95" in metrics
    assert "cvar_95" in metrics
    assert "security_spend" in metrics
    assert "rosi" in metrics
    assert "risk_reduction_pct" in metrics

    # Currency units and descriptions must be clear
    assert "INR" in metrics["baseline_eal"]["unit"]
    assert "description" in metrics["baseline_eal"]


def test_technical_dashboard_endpoint_structure():
    """Verify technical dashboard returns asset telemetry, vulnerabilities, freshness, assumptions."""
    resp = client.get("/api/dashboard/technical")
    assert resp.status_code == 200
    data = resp.json()

    assert "assets" in data
    assert "vulnerabilities" in data
    assert "data_source_freshness" in data
    assert "scenario_assumptions" in data
    assert "pagination" in data

    # Check pagination metadata
    assert data["pagination"]["page"] == 1
    assert data["pagination"]["page_size"] == 20

    # Ensure no secrets leaked in data source freshness or metadata
    sources = data["data_source_freshness"]
    for src in sources:
        assert "password" not in str(src).lower()
        assert "token" not in str(src).lower()
        assert "secret" not in str(src).lower()
        assert "freshness_status" in src


def test_technical_dashboard_pagination_and_filters():
    """Verify filtering and pagination parameters on technical dashboard."""
    resp = client.get("/api/dashboard/technical?page=1&page_size=2&criticality=Critical")
    assert resp.status_code == 200
    data = resp.json()
    assert data["pagination"]["page"] == 1
    assert data["pagination"]["page_size"] == 2
    for asset in data["assets"]:
        assert asset["criticality"].lower() == "critical"


def test_general_dashboard_overview():
    """Verify backwards-compatible /api/dashboard endpoint."""
    resp = client.get("/api/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "executive" in data
    assert "technical_summary" in data
    assert "timestamp" in data
