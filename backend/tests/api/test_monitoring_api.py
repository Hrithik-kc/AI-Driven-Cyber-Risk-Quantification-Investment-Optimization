"""API integration tests for Continuous Security Monitoring (FR-21).

Covers:
- GET /api/monitoring/status
- GET /api/monitoring/summary
- POST /api/monitoring/events
- GET /api/monitoring/events
- POST /api/monitoring/scan
- GET /api/monitoring/alerts
- POST /api/monitoring/alerts/{id}/acknowledge
- POST /api/monitoring/alerts/{id}/resolve
- Duplicate alert prevention.
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_monitoring_status_endpoint():
    """Verify monitoring status endpoint returns system health, alert counts, and freshness."""
    resp = client.get("/api/monitoring/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "open_alerts" in data
    assert "total_events" in data
    assert "source_freshness" in data


def test_monitoring_summary_endpoint():
    """Verify monitoring summary metrics."""
    resp = client.get("/api/monitoring/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "severity_breakdown" in data
    assert "open_alerts" in data
    assert "health_indicator" in data


def test_record_and_list_monitoring_events():
    """Verify recording an event and listing it."""
    payload = {
        "event_type": "vulnerability_cvss_updated",
        "severity": "high",
        "title": "CVE-2024-TEST CVSS Increased",
        "description": "NVD updated base CVSS score from 6.5 to 9.1",
        "entity_type": "vulnerability",
        "entity_id": "CVE-2024-TEST",
        "old_value": "6.5",
        "new_value": "9.1",
        "source": "NVDFeedWatcher",
    }
    post_resp = client.post("/api/monitoring/events", json=payload)
    assert post_resp.status_code == 200
    event_data = post_resp.json()
    assert event_data["event_type"] == "vulnerability_cvss_updated"

    # List events
    list_resp = client.get("/api/monitoring/events?entity_type=vulnerability")
    assert list_resp.status_code == 200
    events = list_resp.json()["events"]
    assert any(e["entity_id"] == "CVE-2024-TEST" for e in events)


def test_trigger_scan_and_alert_lifecycle():
    """Verify triggering scan, creating alert, acknowledging, and resolving."""
    # 1. Trigger scan
    scan_resp = client.post("/api/monitoring/scan")
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert "scanned_at" in scan_data
    assert "new_alerts_created" in scan_data

    # 2. List alerts
    alerts_resp = client.get("/api/monitoring/alerts")
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["alerts"]
    assert len(alerts) >= 1

    first_alert = alerts[0]
    alert_id = first_alert["alert_id"]

    # 3. Acknowledge alert
    ack_resp = client.post(f"/api/monitoring/alerts/{alert_id}/acknowledge", json={"user": "SecurityLead"})
    assert ack_resp.status_code == 200
    assert ack_resp.json()["status"] == "acknowledged"

    # 4. Resolve alert
    res_resp = client.post(
        f"/api/monitoring/alerts/{alert_id}/resolve",
        json={"user": "SecurityLead", "notes": "Patched with hotfix v1.4"},
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "resolved"


def test_duplicate_alert_prevention():
    """Scan should not create duplicate open alerts with identical fingerprints."""
    # Trigger first scan
    client.post("/api/monitoring/scan")
    count_1 = client.get("/api/monitoring/alerts?status=open").json()["total"]

    # Trigger second scan immediately
    scan_2 = client.post("/api/monitoring/scan").json()
    count_2 = client.get("/api/monitoring/alerts?status=open").json()["total"]

    # No duplicate open alerts created
    assert scan_2["new_alerts_created"] == 0 or count_2 == count_1

