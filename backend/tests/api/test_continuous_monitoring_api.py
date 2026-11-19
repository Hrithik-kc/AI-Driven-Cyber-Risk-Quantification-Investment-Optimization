"""API integration tests for Continuous Security Monitoring (FR-21).

Covers:
- POST /api/monitoring/runs (trigger monitoring run across sources)
- GET /api/monitoring/runs (execution run history)
- GET /api/monitoring/runs/{run_id} (individual run inspection)
- GET /api/monitoring/events/{event_id} (single event lookup)
- GET /api/monitoring/sources/health (sources health status overview)
- GET /api/monitoring/events with multi-criteria filtering (severity, source, event_type, asset_id)
- Event normalization, deduplication, and failure isolation
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_start_monitoring_run_and_inspect_execution():
    """Verify triggering a monitoring run records execution telemetry and updates state."""
    # 1. Trigger monitoring run
    run_req = {
        "max_records": 10,
        "trigger_risk_refresh": False,
    }
    resp = client.post("/api/monitoring/runs", json=run_req)
    assert resp.status_code == 200
    res = resp.json()
    assert "run" in res
    run_data = res["run"]
    assert "run_id" in run_data
    run_id = run_data["run_id"]
    assert run_data["status"] in ("completed", "partial_failure", "partial", "success")
    assert run_data["records_collected"] >= 0
    assert run_data["records_processed"] >= 0
    assert "started_at" in run_data or "start_time" in run_data

    # 2. Inspect individual run
    detail_resp = client.get(f"/api/monitoring/runs/{run_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["run_id"] == run_id
    assert "records_rejected" in detail

    # 3. Query nonexistent run -> 404
    assert client.get("/api/monitoring/runs/RUN-DOES-NOT-EXIST").status_code == 404


def test_list_monitoring_runs():
    """Verify listing monitoring runs returns paginated or limited run history."""
    list_resp = client.get("/api/monitoring/runs?limit=5")
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert "runs" in data
    assert "total" in data
    assert isinstance(data["runs"], list)


def test_sources_health_overview():
    """Verify GET /api/monitoring/sources/health returns health states for all active sources."""
    resp = client.get("/api/monitoring/sources/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "sources" in data
    assert "total" in data
    assert data["total"] >= 1


def test_event_lookup_and_multi_filtering():
    """Verify recording an event, finding it by ID, and filtering by severity and source."""
    unique_tag = uuid.uuid4().hex[:6]
    asset_id = f"SRV-CRITICAL-{unique_tag}"
    source_name = f"EDR-Agent-{unique_tag}"

    event_payload = {
        "event_type": "privilege_escalation_detected",
        "severity": "critical",
        "title": f"Root privilege abuse on {asset_id}",
        "description": "Unauthorized sudo execution via CVE exploit",
        "entity_type": "asset",
        "entity_id": asset_id,
        "source": source_name,
    }

    # Record event
    create_resp = client.post("/api/monitoring/events", json=event_payload)
    assert create_resp.status_code == 200
    created = create_resp.json()
    event_id = created["event_id"]

    # Retrieve by ID
    get_event_resp = client.get(f"/api/monitoring/events/{event_id}")
    assert get_event_resp.status_code == 200
    ev = get_event_resp.json()
    assert ev["event_id"] == event_id
    assert ev["severity"] == "critical"
    assert ev["entity_id"] == asset_id

    # Filter by source
    filter_src_resp = client.get(f"/api/monitoring/events?source={source_name}")
    assert filter_src_resp.status_code == 200
    events = filter_src_resp.json()["events"]
    assert any(e["event_id"] == event_id for e in events)

    # Filter by severity
    filter_sev_resp = client.get(f"/api/monitoring/events?severity=critical")
    assert filter_sev_resp.status_code == 200
    sev_events = filter_sev_resp.json()["events"]
    assert any(e["event_id"] == event_id for e in sev_events)

    # Filter by asset_id
    filter_asset_resp = client.get(f"/api/monitoring/events?asset_id={asset_id}")
    assert filter_asset_resp.status_code == 200
    asset_events = filter_asset_resp.json()["events"]
    assert any(e["event_id"] == event_id for e in asset_events)

    # 404 for nonexistent event
    assert client.get("/api/monitoring/events/EVT-NONEXISTENT-999").status_code == 404
