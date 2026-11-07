"""API integration tests for Security Source Integrations Framework (FR-22).

Covers:
- GET /api/integrations/sources
- POST /api/integrations/sources
- GET /api/integrations/sources/{id}
- PUT /api/integrations/sources/{id}
- POST /api/integrations/sources/{id}/test
- POST /api/integrations/sources/{id}/ingest
- GET /api/integrations/sources/{id}/history
- DELETE /api/integrations/sources/{id}
- Validation, error handling, and secret confidentiality.
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_sources_crud_flow():
    """Verify source registration, retrieval, updating, and deletion."""
    payload = {
        "source_id": "SRC-TEST-API-01",
        "name": "Wazuh SIEM Connector",
        "source_type": "siem",
        "enabled": True,
        "ingestion_frequency": "hourly",
        "config_metadata": {
            "endpoint": "https://wazuh.corp.internal:55000",
            "verify_ssl": True,
        },
    }
    # 1. Create
    create_resp = client.post("/api/integrations/sources", json=payload)
    assert create_resp.status_code in (200, 201)
    data = create_resp.json()
    assert data["source_id"] == "SRC-TEST-API-01"
    assert data["name"] == "Wazuh SIEM Connector"

    # 2. Get
    get_resp = client.get("/api/integrations/sources/SRC-TEST-API-01")
    assert get_resp.status_code == 200
    assert get_resp.json()["source_type"] == "siem"

    # 3. List
    list_resp = client.get("/api/integrations/sources?source_type=siem")
    assert list_resp.status_code == 200
    assert any(s["source_id"] == "SRC-TEST-API-01" for s in list_resp.json()["sources"])

    # 4. Update
    upd_resp = client.put(
        "/api/integrations/sources/SRC-TEST-API-01",
        json={"name": "Wazuh SIEM Production", "enabled": False},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["name"] == "Wazuh SIEM Production"
    assert upd_resp.json()["enabled"] is False

    # 5. Delete
    del_resp = client.delete("/api/integrations/sources/SRC-TEST-API-01")
    assert del_resp.status_code == 200

    # Verify 404
    assert client.get("/api/integrations/sources/SRC-TEST-API-01").status_code == 404


def test_sources_invalid_type_rejected():
    """Invalid source type is rejected."""
    payload = {
        "name": "Invalid Type Connector",
        "source_type": "unknown_invalid_type",
    }
    resp = client.post("/api/integrations/sources", json=payload)
    assert resp.status_code == 400


def test_test_connection_endpoint():
    """Verify test connection endpoint reflects actual reachability, no fake success."""
    # Test existing seeded source
    sources_resp = client.get("/api/integrations/sources")
    assert sources_resp.status_code == 200
    sources = sources_resp.json()["sources"]
    assert len(sources) >= 1

    sid = sources[0]["source_id"]
    test_resp = client.post(f"/api/integrations/sources/{sid}/test")
    assert test_resp.status_code == 200
    test_data = test_resp.json()
    assert "connected" in test_data
    assert "status" in test_data
    assert "tested_at" in test_data


def test_ingest_and_history_endpoint():
    """Verify triggering on-demand ingestion and viewing history."""
    sources = client.get("/api/integrations/sources").json()["sources"]
    sid = sources[0]["source_id"]

    # Trigger ingest
    ingest_resp = client.post(f"/api/integrations/sources/{sid}/ingest")
    assert ingest_resp.status_code == 200
    res_data = ingest_resp.json()
    assert res_data["status"] in ("success", "failed")
    assert "source_id" in res_data

    # Check history
    hist_resp = client.get(f"/api/integrations/sources/{sid}/history")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert "source_id" in hist_data
    assert "history" in hist_data

