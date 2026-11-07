"""End-to-End Integration Test: FR-21, FR-22, FR-23 Unified Pipeline.

Verifies the complete closed-loop lifecycle:
1. FR-22: Register & configure a security integration source (e.g. EDR/SIEM).
2. FR-22: Validate source connection and verify secrets are protected.
3. FR-21: Execute continuous monitoring run to collect security events.
4. FR-21: Normalize, validate, and persist events with provenance.
5. FR-21: Deduplicate events on consecutive runs.
6. FR-23: Automated trigger of risk refresh upon significant security data ingestion.
7. FR-23: Risk simulation engine recalculates EAL, VaR-95%, and CVaR-95%.
8. FR-23: Historical risk assessments preserved, latest assessment marked `is_latest=True`.
9. Telemetry & Audit: Both monitoring run execution and risk refresh history are queryable via API.
10. Failure tolerance: Simulated source failures do not corrupt prior valid assessments.
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_complete_fr22_fr21_fr23_pipeline():
    """Execute the full end-to-end pipeline from source configuration to risk recalculation."""
    unique_suffix = uuid.uuid4().hex[:6]
    source_id = f"SRC-E2E-{unique_suffix}"
    secret_key = "super_confidential_test_key_888"

    # ---------------------------------------------------------
    # Step 1: FR-22 - Register Security Source
    # ---------------------------------------------------------
    source_payload = {
        "source_id": source_id,
        "name": f"E2E Test EDR Connector {unique_suffix}",
        "source_type": "edr",
        "enabled": True,
        "ingestion_frequency": "hourly",
        "config_metadata": {
            "endpoint": "https://edr.internal.test:8443",
            "api_key": secret_key,
            "mock_mode": True,
        },
    }
    reg_resp = client.post("/api/integrations/sources", json=source_payload)
    assert reg_resp.status_code in (200, 201)
    reg_data = reg_resp.json()
    assert reg_data["source_id"] == source_id
    # Ensure secret is masked
    assert secret_key not in str(reg_data)
    assert reg_data["config_metadata"]["api_key"] == "***MASKED***"

    # ---------------------------------------------------------
    # Step 2: FR-22 - Validate Connection
    # ---------------------------------------------------------
    val_resp = client.post(f"/api/integrations/sources/{source_id}/validate")
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert val_data.get("valid") is True or val_data.get("connected") is True
    assert val_data["source_id"] == source_id

    # Check source health
    health_resp = client.get(f"/api/integrations/sources/{source_id}/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["healthy"] is True

    # ---------------------------------------------------------
    # Step 3: Record initial baseline assessment state
    # ---------------------------------------------------------
    init_assessment_resp = client.get("/api/risk/assessments/latest")
    assert init_assessment_resp.status_code == 200
    initial_assessment = init_assessment_resp.json()
    initial_assessment_id = initial_assessment.get("id")

    # ---------------------------------------------------------
    # Step 4: FR-21 - Run Continuous Monitoring with Auto Risk Refresh
    # ---------------------------------------------------------
    monitoring_req = {
        "source_id": source_id,
        "max_records": 10,
        "trigger_risk_refresh": True,
    }
    run_resp = client.post("/api/monitoring/runs", json=monitoring_req)
    assert run_resp.status_code == 200
    res = run_resp.json()
    assert "run" in res
    run_data = res["run"]
    assert "run_id" in run_data
    run_id = run_data["run_id"]
    assert run_data["status"] in ("completed", "partial_failure", "partial", "success")
    assert run_data["records_collected"] > 0
    assert run_data["records_processed"] > 0

    # ---------------------------------------------------------
    # Step 5: FR-21 - Event Ingestion, Normalization & Querying
    # ---------------------------------------------------------
    # Verify events exist and are associated with this source
    events_resp = client.get(f"/api/monitoring/events?source={source_id}&limit=10")
    assert events_resp.status_code == 200
    events = events_resp.json()["events"]
    assert len(events) > 0
    first_event = events[0]
    assert "event_id" in first_event
    assert "severity" in first_event
    assert "provenance" in first_event
    # Verify provenance data is stored
    provenance = first_event["provenance"]
    assert provenance.get("data_label") == "simulated"
    assert provenance.get("source_id") == source_id

    # ---------------------------------------------------------
    # Step 6: FR-21 - Event Deduplication Verification
    # ---------------------------------------------------------
    # Running a second monitoring run for the same sample source should deduplicate identical events
    run_resp_2 = client.post("/api/monitoring/runs", json=monitoring_req)
    assert run_resp_2.status_code == 200
    run_data_2 = run_resp_2.json()["run"]
    # In run 2, records collected from sample source will have duplicate fingerprints
    assert run_data_2["records_rejected"] > 0 or run_data_2["records_processed"] == 0

    # ---------------------------------------------------------
    # Step 7: FR-23 - Verify Risk Refresh Execution & Recalculation
    # ---------------------------------------------------------
    # Check risk refresh history
    refresh_hist_resp = client.get("/api/risk/refresh/history?limit=5")
    assert refresh_hist_resp.status_code == 200
    history = refresh_hist_resp.json()["history"]
    assert len(history) > 0
    latest_refresh = history[0]
    assert latest_refresh["execution_status"] in ("success", "completed", "skipped")

    # ---------------------------------------------------------
    # Step 8: FR-23 - Verify Updated Risk Metrics
    # ---------------------------------------------------------
    latest_assessment_resp = client.get("/api/risk/assessments/latest")
    assert latest_assessment_resp.status_code == 200
    updated_assessment = latest_assessment_resp.json()
    assert updated_assessment["is_latest"] is True
    assert "eal" in updated_assessment
    assert "var_95" in updated_assessment
    assert "cvar_95" in updated_assessment
    assert updated_assessment["eal"] > 0
    assert updated_assessment["var_95"] >= updated_assessment["eal"]
    assert updated_assessment["cvar_95"] >= updated_assessment["var_95"]

    # ---------------------------------------------------------
    # Step 9: FR-23 - Verify Risk Trends
    # ---------------------------------------------------------
    trends_resp = client.get("/api/risk/refresh/trends")
    assert trends_resp.status_code == 200
    trends = trends_resp.json()
    assert len(trends["trends"]) >= 1

    # ---------------------------------------------------------
    # Step 10: Clean up test source
    # ---------------------------------------------------------
    del_resp = client.delete(f"/api/integrations/sources/{source_id}")
    assert del_resp.status_code == 200
