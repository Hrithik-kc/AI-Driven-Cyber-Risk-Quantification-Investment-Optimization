"""API tests for Asset Management (FR-06)."""

import uuid
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_assets_api_crud_flow():
    unique_id = f"AST-API-{uuid.uuid4().hex[:6].upper()}"

    # 1. Create
    payload = {
        "asset_id": unique_id,
        "asset_type": "Database",
        "criticality": "Critical",
        "asset_value_inr": 750000.0,
        "internet_exposed": True,
        "owner": "DataPlatform",
    }
    create_resp = client.post("/api/assets", json=payload)
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["asset_id"] == unique_id
    assert data["criticality"] == "Critical"

    # 2. Get
    get_resp = client.get(f"/api/assets/{unique_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["asset_id"] == unique_id
    assert "vulnerabilities" in get_resp.json()

    # 3. List
    list_resp = client.get(f"/api/assets?criticality=Critical&internet_exposed=true")
    assert list_resp.status_code == 200
    assert any(a["asset_id"] == unique_id for a in list_resp.json()["assets"])

    # 4. Update
    upd_resp = client.put(f"/api/assets/{unique_id}", json={"criticality": "Medium", "owner": "CorePlatform"})
    assert upd_resp.status_code == 200
    assert upd_resp.json()["criticality"] == "Medium"
    assert upd_resp.json()["owner"] == "CorePlatform"

    # 5. Delete
    del_resp = client.delete(f"/api/assets/{unique_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deactivated"


def test_assets_api_404_and_validation():
    # 404 for nonexistent
    resp = client.get("/api/assets/AST-NONEXISTENT-9999")
    assert resp.status_code == 404

    # Duplicate creation error
    payload = {
        "asset_id": "AST-101",
        "asset_type": "Server",
        "criticality": "Low",
    }
    dup_resp = client.post("/api/assets", json=payload)
    assert dup_resp.status_code == 400

