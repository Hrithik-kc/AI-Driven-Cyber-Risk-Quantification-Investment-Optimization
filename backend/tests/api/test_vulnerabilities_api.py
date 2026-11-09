"""API tests for Vulnerability Management (FR-05)."""

import uuid
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_vulnerabilities_api_crud_flow():
    unique_cve = f"CVE-2026-API-{uuid.uuid4().hex[:6].upper()}"

    # 1. Create
    payload = {
        "cve_id": unique_cve,
        "asset_id": "AST-101",
        "cvss_score": 9.1,
        "known_exploited": True,
        "status": "open",
        "source": "APITestSuite",
    }
    create_resp = client.post("/api/vulnerabilities", json=payload)
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["cve_id"] == unique_cve
    assert data["severity"] == "Critical"
    assert data["known_exploited"] is True

    # 2. Get
    get_resp = client.get(f"/api/vulnerabilities/{unique_cve}")
    assert get_resp.status_code == 200
    assert get_resp.json()["cve_id"] == unique_cve

    # 3. List with filters
    list_resp = client.get(f"/api/vulnerabilities?severity=critical&known_exploited=true")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["summary"]["critical_count"] >= 1
    assert any(v["cve_id"] == unique_cve for v in list_data["vulnerabilities"])

    # 4. Update
    upd_resp = client.put(f"/api/vulnerabilities/{unique_cve}", json={"status": "in_progress", "cvss_score": 8.0})
    assert upd_resp.status_code == 200
    assert upd_resp.json()["status"] == "in_progress"
    assert upd_resp.json()["cvss_score"] == 8.0

    # 5. Delete
    del_resp = client.delete(f"/api/vulnerabilities/{unique_cve}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deactivated"


def test_vulnerabilities_api_404_and_validation():
    # 404 for unknown
    resp = client.get("/api/vulnerabilities/CVE-DOES-NOT-EXIST-9999")
    assert resp.status_code == 404

    # 400 for bad CVSS
    resp_bad = client.post("/api/vulnerabilities", json={
        "cve_id": "CVE-TEST-BAD",
        "asset_id": "AST-101",
        "cvss_score": 11.5,
    })
    assert resp_bad.status_code in (400, 422)

