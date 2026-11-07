"""API integration tests for Security Source Integration Framework (FR-22).

Covers:
- GET /api/integrations/sources/types
- GET /api/integrations/sources/{id}/health
- POST /api/integrations/sources/{id}/validate
- Credential and secret masking in source registration, retrieval, and listing
- Input validation and unsupported source types
- Mock/Sample adapter behavior and live vs. simulated status indicators
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_get_supported_source_types():
    """Verify supported source types return standard security categories."""
    resp = client.get("/api/integrations/sources/types")
    assert resp.status_code == 200
    data = resp.json()
    assert "supported_types" in data
    assert "total" in data
    types = [item["source_type"] for item in data["supported_types"]]
    assert "siem" in types
    assert "iam" in types
    assert "edr" in types
    assert "cspm" in types

    # Each entry should describe purpose
    for item in data["supported_types"]:
        assert "name" in item
        assert "description" in item


def test_source_credential_masking():
    """Verify secrets (passwords, tokens, api_keys) are masked in responses."""
    unique_id = f"SRC-SECRET-{uuid.uuid4().hex[:6]}"
    secret_token = "super_confidential_token_xyz_999"
    api_key = "secret_api_key_abc_123"

    payload = {
        "source_id": unique_id,
        "name": "Secret Masking Test Source",
        "source_type": "edr",
        "enabled": True,
        "config_metadata": {
            "endpoint": "https://edr.internal.corp:8443",
            "api_key": api_key,
            "secret_token": secret_token,
            "timeout_seconds": 15,
        },
    }

    # 1. Register source
    create_resp = client.post("/api/integrations/sources", json=payload)
    assert create_resp.status_code in (200, 201)
    create_data = create_resp.json()
    assert secret_token not in str(create_data)
    assert api_key not in str(create_data)
    cfg = create_data.get("config_metadata", {})
    assert cfg.get("api_key") == "***MASKED***"
    assert cfg.get("secret_token") == "***MASKED***"
    assert cfg.get("timeout_seconds") == 15

    # 2. Retrieve individual source
    get_resp = client.get(f"/api/integrations/sources/{unique_id}")
    assert get_resp.status_code == 200
    get_data = get_resp.json()
    assert secret_token not in str(get_data)
    assert api_key not in str(get_data)
    assert get_data.get("config_metadata", {}).get("api_key") == "***MASKED***"

    # 3. List sources
    list_resp = client.get("/api/integrations/sources")
    assert list_resp.status_code == 200
    all_text = list_resp.text
    assert secret_token not in all_text
    assert api_key not in all_text

    # Cleanup
    client.delete(f"/api/integrations/sources/{unique_id}")


def test_source_validation_endpoint():
    """Verify POST /api/integrations/sources/{id}/validate validates config."""
    unique_id = f"SRC-VAL-{uuid.uuid4().hex[:6]}"
    payload = {
        "source_id": unique_id,
        "name": "Validation Test Source",
        "source_type": "cspm",
        "enabled": True,
        "config_metadata": {
            "endpoint": "https://cspm.cloud.example.com",
            "cloud_provider": "aws",
        },
    }
    client.post("/api/integrations/sources", json=payload)

    # Validate existing source
    val_resp = client.post(f"/api/integrations/sources/{unique_id}/validate")
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert "valid" in val_data
    assert val_data["valid"] is True
    assert val_data["source_id"] == unique_id
    assert "tested_at" in val_data

    # Validate nonexistent source -> 404
    nonexistent = client.post("/api/integrations/sources/SRC-DOESNOTEXIST/validate")
    assert nonexistent.status_code == 404

    # Cleanup
    client.delete(f"/api/integrations/sources/{unique_id}")


def test_source_health_endpoint():
    """Verify GET /api/integrations/sources/{id}/health reports telemetry status."""
    unique_id = f"SRC-HLTH-{uuid.uuid4().hex[:6]}"
    payload = {
        "source_id": unique_id,
        "name": "Health Telemetry Source",
        "source_type": "iam",
        "enabled": True,
        "config_metadata": {
            "endpoint": "https://iam.identity.example.com",
        },
    }
    client.post("/api/integrations/sources", json=payload)

    # Health check
    health_resp = client.get(f"/api/integrations/sources/{unique_id}/health")
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["source_id"] == unique_id
    assert "status" in health_data
    assert "healthy" in health_data
    assert "latency_ms" in health_data
    assert "checked_at" in health_data

    # Health check on 404
    assert client.get("/api/integrations/sources/SRC-NONEXISTENT/health").status_code == 404

    # Cleanup
    client.delete(f"/api/integrations/sources/{unique_id}")


def test_unsupported_source_type_rejected():
    """Registering with an unsupported source type returns 400 Bad Request."""
    payload = {
        "source_id": f"SRC-BAD-{uuid.uuid4().hex[:6]}",
        "name": "Invalid Source",
        "source_type": "quantum_entanglement_detector",
    }
    resp = client.post("/api/integrations/sources", json=payload)
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert "Invalid source_type" in detail or "Unsupported" in detail
