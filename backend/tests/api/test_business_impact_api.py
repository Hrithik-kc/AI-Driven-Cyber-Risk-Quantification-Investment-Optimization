"""API integration tests for Business Impact & Operational Downtime endpoints (FR-25).

Covers:
- POST /api/business-impact/calculate
- GET /api/business-impact/services
- GET /api/business-impact/summary
- Input validation, double-counting safeguards, and risk simulation.
"""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_calculate_business_impact_direct_success():
    """Verify calculating downtime loss via API."""
    payload = {
        "outage_hours": 12.0,
        "hourly_cost": 50000.0,
        "direct_loss": 100000.0,
        "already_in_loss_magnitude": False,
        "criticality": "Critical",
        "asset_id": "AST-101",
        "service_id": "SRV-PAYMENT",
    }
    resp = client.post("/api/business-impact/calculate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    impact = data["impact"]
    assert impact["gross_downtime_loss"] == 600000.0
    assert impact["total_financial_loss"] == 700000.0
    assert impact["double_counting_prevented"] is False
    assert impact["criticality"] == "Critical"


def test_calculate_business_impact_double_counting_prevented():
    """Verify that when already_in_loss_magnitude is true, incremental downtime is 0."""
    payload = {
        "outage_hours": 24.0,
        "hourly_cost": 100000.0,
        "direct_loss": 500000.0,
        "already_in_loss_magnitude": True,
    }
    resp = client.post("/api/business-impact/calculate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    impact = data["impact"]
    assert impact["gross_downtime_loss"] == 2400000.0
    assert impact["incremental_downtime_loss"] == 0.0
    assert impact["total_financial_loss"] == 500000.0
    assert impact["double_counting_prevented"] is True


def test_calculate_business_impact_with_risk_simulation():
    """Verify direct downtime calculation with integrated Monte Carlo risk simulation."""
    payload = {
        "outage_hours": 8.0,
        "hourly_cost": 25000.0,  # 200k gross
        "direct_loss": 0.0,
        "already_in_loss_magnitude": False,
        "integrate_risk": True,
        "lef": 0.4,
        "base_lm_mean": 200000.0,
        "base_lm_std": 0.2,
        "iterations": 2000,
        "random_seed": 42,
    }
    resp = client.post("/api/business-impact/calculate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "risk_integration" in data
    risk = data["risk_integration"]
    assert risk["baseline_metrics"]["eal"] > 0
    assert risk["integrated_metrics"]["eal"] > risk["baseline_metrics"]["eal"]
    assert risk["metric_changes"]["delta_eal"] > 0


def test_calculate_business_impact_negative_values_returns_422():
    """Verify negative duration returns validation error."""
    payload = {
        "outage_hours": -10.0,
        "hourly_cost": 50000.0,
    }
    resp = client.post("/api/business-impact/calculate", json=payload)
    assert resp.status_code == 422


def test_list_business_services():
    """Verify listing business services via API."""
    resp = client.get("/api/business-impact/services")
    assert resp.status_code == 200
    data = resp.json()
    assert "services" in data
    assert data["total"] >= 1
    srv_ids = [s["service_id"] for s in data["services"]]
    assert "SRV-PAYMENT" in srv_ids


def test_get_business_impact_summary():
    """Verify retrieving aggregated business impact summary from DB."""
    resp = client.get("/api/business-impact/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "aggregation" in data
    assert data["aggregation"]["total_financial_loss"] > 0
