"""Unit tests for Security Source Integration Adapters (FR-22).

Covers:
- Adapter interface compliance across SIEM, IAM, EDR, CSPM.
- Connection validation with real checks.
- Secret masking in configurations.
- Adapter registry discovery and factory methods.
- Clear mock/simulated identification.
- Error handling on missing configurations or unsupported types.
"""

import os
import pytest

from backend.app.adapters.base import (
    SourceAdapter,
    SourceType,
    SourceStatus,
    mask_secret_dict,
)
from backend.app.adapters.registry import (
    create_adapter,
    get_adapter_class,
    get_supported_source_types,
    get_supported_source_type_names,
    register_adapter,
)
from backend.app.adapters.siem_sample import SiemSampleAdapter
from backend.app.adapters.iam_sample import IamSampleAdapter
from backend.app.adapters.edr_sample import EdrSampleAdapter
from backend.app.adapters.cspm_sample import CspmSampleAdapter


def test_secret_masking():
    """Verify passwords, tokens, and api_keys are masked while env_var keys are preserved."""
    cfg = {
        "endpoint": "https://siem.corp.internal",
        "api_key": "super-secret-key-value",
        "client_secret": "my-client-secret-12345",
        "api_key_env_var": "SIEM_API_KEY",  # Name of env var, not secret itself
        "nested": {
            "auth_token": "bearer-token-secret-999",
            "verify_ssl": True,
        },
    }
    masked = mask_secret_dict(cfg)
    assert masked["endpoint"] == "https://siem.corp.internal"
    assert masked["api_key"] == "***MASKED***"
    assert masked["client_secret"] == "***MASKED***"
    assert masked["api_key_env_var"] == "SIEM_API_KEY"
    assert masked["nested"]["auth_token"] == "***MASKED***"
    assert masked["nested"]["verify_ssl"] is True


def test_registry_discovery():
    """Verify discovery of supported source types and metadata."""
    types = get_supported_source_types()
    assert len(types) >= 4
    type_names = {t["source_type"] for t in types}
    assert "siem" in type_names
    assert "iam" in type_names
    assert "edr" in type_names
    assert "cspm" in type_names

    # Check mock labeling
    siem_type = next(t for t in types if t["source_type"] == "siem")
    assert siem_type["is_mock"] is True
    assert siem_type["data_label"] == "simulated"


def test_create_adapter_factory():
    """Verify creating registered adapters."""
    siem = create_adapter("SRC-S1", "siem", "Wazuh SIEM", {"endpoint": "https://wazuh.local"})
    assert isinstance(siem, SiemSampleAdapter)
    assert siem.source_type == SourceType.SIEM
    assert siem.is_mock is True

    iam = create_adapter("SRC-I1", "iam", "Okta IAM", {"endpoint": "https://okta.local"})
    assert isinstance(iam, IamSampleAdapter)

    edr = create_adapter("SRC-E1", "edr", "CrowdStrike EDR", {"endpoint": "https://cs.local"})
    assert isinstance(edr, EdrSampleAdapter)

    cspm = create_adapter("SRC-C1", "cspm", "AWS Security Hub", {"endpoint": "https://aws.local"})
    assert isinstance(cspm, CspmSampleAdapter)


def test_unsupported_source_type_raises():
    """Unsupported source type raises ValueError."""
    with pytest.raises(ValueError, match="Unsupported source_type"):
        create_adapter("SRC-X", "non_existent_type", "Bad Adapter")


def test_siem_adapter_lifecycle():
    """Verify SIEM adapter test_connection, fetch_data, and normalize_data."""
    # 1. Connection test with missing endpoint fails
    bad_adapter = SiemSampleAdapter("S1", "Bad SIEM", {})
    conn_fail = bad_adapter.test_connection()
    assert conn_fail["success"] is False
    assert "endpoint" in conn_fail["message"].lower()

    # 2. Connection test with endpoint succeeds
    good_adapter = SiemSampleAdapter("S1", "Good SIEM", {"endpoint": "https://siem.example.com"})
    conn_ok = good_adapter.test_connection()
    assert conn_ok["success"] is True
    assert conn_ok["details"]["is_mock"] is True
    assert conn_ok["details"]["data_label"] == "simulated"

    # 3. Fetch data
    raw = good_adapter.fetch_data()
    assert "raw_records" in raw
    assert len(raw["raw_records"]) >= 1
    assert raw["metadata"]["is_mock"] is True

    # 4. Normalize data
    normalized = good_adapter.normalize_data(raw)
    assert len(normalized) >= 1
    first = normalized[0]
    assert first["source_id"] == "S1"
    assert first["event_type"] == "siem_alert"
    assert first["data_label"] == "simulated"
    assert first["is_mock"] is True


def test_edr_adapter_normalization():
    """Verify EDR adapter detects endpoints and extracts CVE references."""
    adapter = EdrSampleAdapter("E1", "Falcon EDR", {"endpoint": "https://falcon.example.com"})
    raw = adapter.fetch_data()
    norm = adapter.normalize_data(raw)
    assert len(norm) >= 2
    # Check that at least one event contains a cve_id attribute
    has_cve = any(n["attributes"].get("cve_id") for n in norm)
    assert has_cve is True


def test_iam_adapter_normalization():
    """Verify IAM adapter flags MFA gaps on privileged identities."""
    adapter = IamSampleAdapter("I1", "Okta Tenant", {"endpoint": "https://okta.example.com"})
    raw = adapter.fetch_data()
    norm = adapter.normalize_data(raw)
    assert len(norm) >= 1
    assert any("mfa" in n["title"].lower() or "privileged" in n["title"].lower() for n in norm)


def test_cspm_adapter_normalization():
    """Verify CSPM adapter normalizes cloud misconfigurations."""
    adapter = CspmSampleAdapter("C1", "Prisma Cloud", {"endpoint": "https://prisma.example.com"})
    raw = adapter.fetch_data()
    norm = adapter.normalize_data(raw)
    assert len(norm) >= 1
    assert any("public" in n["title"].lower() or "ingress" in n["title"].lower() for n in norm)

