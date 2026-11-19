"""API integration tests for General, Executive, and Technical Dashboards (FR-01, FR-29, & FR-30).

Covers:
- GET /api/dashboard/overview (FR-01 inventory, priority findings, tail-risk, recent assessments)
- GET /api/dashboard/executive (FR-29 financial metrics, service/criticality breakdown, ROSI, spend)
- GET /api/dashboard/technical (FR-30 telemetry, freshness, risk drivers, recommendations, dependency tree)
- GET /api/dashboard (combined overview)
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_overview_dashboard_endpoint():
    """Verify FR-01 Overview dashboard returns inventory counts, priority findings, and recent assessments."""
    resp = client.get("/api/dashboard/overview")
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "success"
    assert "inventory_summary" in data
    assert "risk_quantification" in data
    assert "priority_findings" in data
    assert "recent_assessments" in data

    inv = data["inventory_summary"]
    assert "total_assets" in inv
    assert "critical_assets" in inv
    assert "total_business_services" in inv
    assert "total_vulnerabilities" in inv
    assert "severity_breakdown" in inv

    rq = data["risk_quantification"]
    assert "baseline_eal" in rq
    assert "var_95" in rq
    assert "cvar_95" in rq


def test_executive_dashboard_endpoint():
    """Verify FR-29 executive dashboard returns financial metrics, service breakdowns, and ROSI."""
    resp = client.get("/api/dashboard/executive")
    assert resp.status_code == 200
    data = resp.json()
    assert "metrics" in data
    assert "timestamp" in data
    assert "status" in data
    assert "risk_by_service" in data
    assert "risk_by_criticality" in data
    assert "top_enterprise_exposures" in data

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
    """Verify FR-30 technical dashboard returns telemetry, freshness, drivers, and dependencies."""
    resp = client.get("/api/dashboard/technical")
    assert resp.status_code == 200
    data = resp.json()

    assert "assets" in data
    assert "vulnerabilities" in data
    assert "risk_drivers" in data
    assert "actionable_recommendations" in data
    assert "dependency_tree" in data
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
    assert "overview" in data
    assert "executive" in data
    assert "technical_summary" in data
    assert "timestamp" in data
def test_loss_exceedance_curve_post_and_get_endpoints():
    """Verify POST and GET /api/assess/exceedance return valid curve arrays."""
    # Test POST
    post_res = client.post(
        "/api/assess/exceedance",
        json={"lef": 0.4, "lm_mean": 2_000_000.0, "lm_std": 1.1},
    )
    assert post_res.status_code == 200
    pdata = post_res.json()
    assert "curve" in pdata
    assert "eal" in pdata
    assert "var_95" in pdata
    assert "cvar_95" in pdata
    assert len(pdata["curve"]) >= 10
    assert pdata["curve"][0]["loss"] >= 0.0
    assert 0.0 <= pdata["curve"][0]["exceedance_probability"] <= 1.0

    # Test GET
    get_res = client.get("/api/assess/exceedance")
    assert get_res.status_code == 200
    gdata = get_res.json()
    assert "curve" in gdata
    assert len(gdata["curve"]) >= 10
