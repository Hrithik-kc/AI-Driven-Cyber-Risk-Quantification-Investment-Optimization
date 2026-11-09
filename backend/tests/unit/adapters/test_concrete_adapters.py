"""Unit and integration tests for Concrete Security Source Adapters (FR-32)."""

import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.app.adapters.siem_wazuh import WazuhSiemAdapter
from backend.app.adapters.iam_okta import OktaIamAdapter
from backend.app.adapters.edr_crowdstrike import CrowdstrikeEdrAdapter
from backend.app.adapters.cspm_awshub import AwsSecurityHubCspmAdapter
from backend.app.adapters.registry import create_adapter
from backend.app.adapters.base import mask_secret_dict
from backend.app.main import app

client = TestClient(app)


def test_wazuh_adapter_unconfigured_handling():
    """Verify Wazuh adapter reports unconfigured without crashing or faking connection."""
    adapter = WazuhSiemAdapter(
        source_id="TEST-WAZUH",
        config={"endpoint": "https://wazuh.internal:55000", "api_key_env_var": "NON_EXISTENT_VAR_123"},
    )
    assert adapter.is_mock is False
    res = adapter.test_connection()
    assert res["success"] is False
    assert res["status"] == "unconfigured"
    assert "NON_EXISTENT_VAR_123" in res["message"]
    assert res["details"]["is_mock"] is False


def test_wazuh_adapter_normalization():
    """Verify Wazuh alert normalization into standard schema."""
    adapter = WazuhSiemAdapter(source_id="TEST-WAZUH")
    raw = {
        "raw_records": [
            {
                "id": "WZ-1001",
                "rule": {"id": "5710", "level": 10, "description": "sshd: Attempt to login using a non-existent user"},
                "agent": {"id": "001", "name": "prod-db-01"},
            }
        ]
    }
    normalized = adapter.normalize_data(raw)
    assert len(normalized) == 1
    item = normalized[0]
    assert item["event_id"] == "WZ-1001"
    assert item["severity"] == "high"
    assert item["entity_type"] == "asset"
    assert item["entity_id"] == "001"
    assert item["is_mock"] is False


def test_okta_adapter_unconfigured_and_normalization():
    """Verify Okta IAM adapter handles unconfigured state and normalizes users."""
    adapter = OktaIamAdapter(source_id="TEST-OKTA", config={"endpoint": "", "api_key_env_var": "MISSING_OKTA_KEY"})
    res = adapter.test_connection()
    assert res["success"] is False
    assert res["status"] == "unconfigured"

    raw = {
        "raw_records": [
            {
                "id": "00u12345678",
                "status": "SUSPENDED",
                "profile": {"login": "jane.doe@corp.internal", "email": "jane.doe@corp.internal"},
            }
        ]
    }
    normalized = adapter.normalize_data(raw)
    assert len(normalized) == 1
    assert normalized[0]["severity"] == "medium"
    assert normalized[0]["entity_type"] == "identity"


def test_crowdstrike_adapter_credentials_and_normalization():
    """Verify CrowdStrike EDR adapter verifies credentials and normalizes detections."""
    adapter = CrowdstrikeEdrAdapter(
        source_id="TEST-CS",
        config={"client_id_env_var": "MISSING_CID", "api_key_env_var": "MISSING_CSEC"},
    )
    res = adapter.test_connection()
    assert res["success"] is False
    assert res["status"] == "unconfigured"

    raw = {
        "raw_records": [
            {
                "detection_id": "ldt:123456789",
                "severity": "critical",
                "scenario": "Ransomware Behavior Blocked",
                "description": "Cryptolocker signature identified and terminated.",
                "device": {"device_id": "AST-HOST-55", "hostname": "finance-srv-01"},
            }
        ]
    }
    normalized = adapter.normalize_data(raw)
    assert len(normalized) == 1
    assert normalized[0]["severity"] == "critical"
    assert normalized[0]["entity_id"] == "AST-HOST-55"


def test_aws_security_hub_adapter():
    """Verify AWS Security Hub CSPM adapter unconfigured status and normalization."""
    adapter = AwsSecurityHubCspmAdapter(
        source_id="TEST-AWS",
        config={"client_id_env_var": "MISSING_AK", "api_key_env_var": "MISSING_SK"},
    )
    res = adapter.test_connection()
    assert res["success"] is False
    assert res["status"] == "unconfigured"

    raw = {
        "raw_records": [
            {
                "Id": "arn:aws:securityhub:us-east-1:123:finding/001",
                "Title": "S3 bucket public read access",
                "Severity": {"Label": "HIGH"},
                "Resources": [{"Id": "arn:aws:s3:::customer-invoices"}],
            }
        ]
    }
    normalized = adapter.normalize_data(raw)
    assert len(normalized) == 1
    assert normalized[0]["severity"] == "high"
    assert normalized[0]["entity_type"] == "cloud_resource"
    assert normalized[0]["entity_id"] == "arn:aws:s3:::customer-invoices"


def test_adapter_registry_factory():
    """Verify registry instantiates concrete vs sample adapters properly."""
    concrete_wazuh = create_adapter("SRC-1", "wazuh", "Wazuh Live")
    assert isinstance(concrete_wazuh, WazuhSiemAdapter)
    assert concrete_wazuh.is_mock is False

    mock_siem = create_adapter("SRC-2", "siem", "SIEM Mock")
    assert mock_siem.is_mock is True


def test_secret_masking():
    """Verify mask_secret_dict strictly hides passwords and tokens while keeping env var names."""
    cfg = {
        "endpoint": "https://siem.corp.internal",
        "api_key_env_var": "WAZUH_API_KEY",
        "raw_token": "sk-1234567890123456789012345",
        "password": "supersecretpassword",
    }
    masked = mask_secret_dict(cfg)
    assert masked["api_key_env_var"] == "WAZUH_API_KEY"
    assert masked["raw_token"] == "***MASKED***"
    assert masked["password"] == "***MASKED***"
    assert masked["endpoint"] == "https://siem.corp.internal"


def test_sources_status_and_refresh_api():
    """Verify /sources/status and /sources/{source_type}/refresh endpoints."""
    # Status endpoint
    resp = client.get("/sources/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_sources" in data
    assert "sources" in data

    # Refresh endpoint
    refresh_resp = client.post("/sources/siem/refresh")
    assert refresh_resp.status_code in (200, 404)
