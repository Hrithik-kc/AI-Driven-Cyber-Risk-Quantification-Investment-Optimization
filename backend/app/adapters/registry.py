"""Adapter Registry for Security Source Integrations (FR-22)."""

from __future__ import annotations

import time
from typing import Any, Type

from backend.app.adapters.base import SourceAdapter, SourceType
from backend.app.adapters.siem_sample import SiemSampleAdapter
from backend.app.adapters.iam_sample import IamSampleAdapter
from backend.app.adapters.edr_sample import EdrSampleAdapter
from backend.app.adapters.cspm_sample import CspmSampleAdapter
from backend.app.adapters.siem_wazuh import WazuhSiemAdapter
from backend.app.adapters.iam_okta import OktaIamAdapter
from backend.app.adapters.edr_crowdstrike import CrowdstrikeEdrAdapter
from backend.app.adapters.cspm_awshub import AwsSecurityHubCspmAdapter


class BaseSampleAdapter(SourceAdapter):
    """Reusable sample adapter demonstrating testing and ingestion contracts."""

    is_mock: bool = True

    def test_connection(self) -> dict[str, Any]:
        start = time.time()
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        api_key_var = self.config.get("api_key_env_var")
        has_key = bool(self.get_credential("api_key_env_var")) if api_key_var else True

        latency_ms = round((time.time() - start) * 1000 + 15.0, 2)
        if not endpoint:
            return {
                "success": False,
                "latency_ms": latency_ms,
                "message": "Missing required 'endpoint' or 'base_url' configuration.",
                "details": {"endpoint_configured": False, "is_mock": True},
            }

        return {
            "success": True,
            "latency_ms": latency_ms,
            "message": f"[MOCK] Successfully connected to {self.name} at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "ssl_verified": self.config.get("verify_ssl", True),
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        return {
            "raw_records": [
                {"id": f"{self.source_id}-001", "type": self.config.get("target_type", "asset")},
            ],
            "metadata": {
                "source_name": self.name,
                "records_count": 1,
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def normalize_data(self, raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        return raw_data.get("raw_records", [])


_CONCRETE_ADAPTERS: dict[str, Type[SourceAdapter]] = {
    SourceType.SIEM.value: WazuhSiemAdapter,
    SourceType.IAM.value: OktaIamAdapter,
    SourceType.EDR.value: CrowdstrikeEdrAdapter,
    SourceType.CSPM.value: AwsSecurityHubCspmAdapter,
    "wazuh": WazuhSiemAdapter,
    "okta": OktaIamAdapter,
    "crowdstrike": CrowdstrikeEdrAdapter,
    "aws_security_hub": AwsSecurityHubCspmAdapter,
}

_SAMPLE_ADAPTERS: dict[str, Type[SourceAdapter]] = {
    SourceType.SIEM.value: SiemSampleAdapter,
    SourceType.IAM.value: IamSampleAdapter,
    SourceType.EDR.value: EdrSampleAdapter,
    SourceType.CSPM.value: CspmSampleAdapter,
    SourceType.ASSET_INVENTORY.value: BaseSampleAdapter,
    SourceType.THREAT_INTEL.value: BaseSampleAdapter,
    SourceType.CSV.value: BaseSampleAdapter,
}

_ADAPTER_REGISTRY: dict[str, Type[SourceAdapter]] = {
    **_SAMPLE_ADAPTERS,
    "wazuh": WazuhSiemAdapter,
    "okta": OktaIamAdapter,
    "crowdstrike": CrowdstrikeEdrAdapter,
    "aws_security_hub": AwsSecurityHubCspmAdapter,
}


def register_adapter(source_type: str | SourceType, adapter_cls: Type[SourceAdapter]) -> None:
    """Register an adapter class for a given source type."""
    key = source_type.value if isinstance(source_type, SourceType) else source_type.lower()
    _ADAPTER_REGISTRY[key] = adapter_cls


def get_adapter_class(source_type: str | SourceType) -> Type[SourceAdapter]:
    """Retrieve the adapter class for a source type, falling back to BaseSampleAdapter."""
    key = source_type.value if isinstance(source_type, SourceType) else source_type.lower()
    return _ADAPTER_REGISTRY.get(key, BaseSampleAdapter)


def is_source_type_supported(source_type: str) -> bool:
    """Check whether a source type is supported by the registry."""
    key = source_type.lower().strip()
    return key in _ADAPTER_REGISTRY or key in {t.value for t in SourceType}


def create_adapter(
    source_id: str,
    source_type: str,
    name: str,
    config: dict[str, Any] | None = None,
) -> SourceAdapter:
    """Instantiate an adapter with the registered class.

    If a specific vendor is requested (e.g. 'wazuh', 'okta', 'crowdstrike', 'aws_security_hub')
    or 'vendor' is specified in config, instantiates the concrete vendor adapter.
    Otherwise defaults to the sample adapter for standard simulation/testing.
    """
    key = source_type.lower().strip()
    cfg = config or {}
    vendor = (cfg.get("vendor") or cfg.get("provider") or "").lower().strip()
    is_concrete = cfg.get("concrete", False) or cfg.get("live", False)

    if key in ("wazuh", "okta", "crowdstrike", "aws_security_hub"):
        cls = _CONCRETE_ADAPTERS[key]
    elif vendor in ("wazuh", "okta", "crowdstrike", "aws_security_hub"):
        cls = _CONCRETE_ADAPTERS[vendor]
    elif is_concrete and key in _CONCRETE_ADAPTERS:
        cls = _CONCRETE_ADAPTERS[key]
    elif key in _SAMPLE_ADAPTERS:
        cls = _SAMPLE_ADAPTERS[key]
    elif key in _ADAPTER_REGISTRY:
        cls = _ADAPTER_REGISTRY[key]
    else:
        valid = sorted(get_supported_source_type_names())
        raise ValueError(f"Unsupported source_type '{source_type}'. Supported types: {valid}")

    return cls(source_id=source_id, name=name, config=cfg)


def get_supported_source_type_names() -> list[str]:
    """Return all supported source type keys."""
    return sorted(list(_ADAPTER_REGISTRY.keys()))


def get_supported_source_types() -> list[dict[str, Any]]:
    """Return catalog of supported security data source types and their metadata."""
    metadata = {
        SourceType.SIEM.value: {
            "name": "Security Information & Event Management (SIEM)",
            "description": "Log correlation, brute force detections, and network security telemetry.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var", "verify_ssl"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["Wazuh", "Splunk", "QRadar", "Elastic SIEM"],
        },
        SourceType.IAM.value: {
            "name": "Identity & Access Management (IAM)",
            "description": "User directory, MFA compliance, privileged access anomalies.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var", "tenant_id"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["Okta", "Microsoft Entra ID", "Keycloak", "Ping"],
        },
        SourceType.EDR.value: {
            "name": "Endpoint Detection & Response (EDR)",
            "description": "Host-level threat detection, malware quarantine, and patch telemetry.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var", "client_id_env_var"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["CrowdStrike Falcon", "SentinelOne", "Microsoft Defender"],
        },
        SourceType.CSPM.value: {
            "name": "Cloud Security Posture Management (CSPM)",
            "description": "Cloud misconfigurations, storage permissions, and infrastructure compliance.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var", "cloud_provider"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["AWS Security Hub", "Wiz", "Prisma Cloud"],
        },
        SourceType.ASSET_INVENTORY.value: {
            "name": "Asset Inventory & CMDB",
            "description": "Hardware and software asset inventory synchronization.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["ServiceNow", "Lansweeper", "Device42"],
        },
        SourceType.THREAT_INTEL.value: {
            "name": "Threat Intelligence Feed",
            "description": "External vulnerability catalogs, CISA KEV feeds, and CVSS indicators.",
            "required_config": ["endpoint"],
            "optional_config": ["api_key_env_var"],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": ["NVD", "CISA KEV", "MISP"],
        },
        SourceType.CSV.value: {
            "name": "CSV File Ingestion",
            "description": "Manual or batch offline security dataset uploads.",
            "required_config": [],
            "optional_config": ["file_path"],
            "is_mock": False,
            "data_label": "imported",
            "supported_vendors": ["Standard Platform CSV"],
        },
    }

    results = []
    for st_name in get_supported_source_type_names():
        info = metadata.get(st_name, {
            "name": st_name.upper(),
            "description": f"Custom {st_name} security adapter",
            "required_config": ["endpoint"],
            "optional_config": [],
            "is_mock": True,
            "data_label": "simulated",
            "supported_vendors": [],
        })
        results.append({
            "source_type": st_name,
            **info,
        })
    return results
