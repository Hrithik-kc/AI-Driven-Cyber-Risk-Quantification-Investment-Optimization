"""Concrete Wazuh SIEM Security Source Adapter (FR-32).

Connects to Wazuh REST API (or compatible SIEM endpoint) for live security monitoring,
credential acquisition via environment variables, connection verification, and data normalization.
"""

from __future__ import annotations

import os
import time
from typing import Any
import httpx

from backend.app.adapters.base import SourceAdapter, SourceType, NormalizedSecurityRecord


class WazuhSiemAdapter(SourceAdapter):
    """Concrete production-grade adapter for Wazuh SIEM."""

    is_mock: bool = False
    source_type: SourceType = SourceType.SIEM

    def __init__(self, source_id: str, name: str = "Wazuh SIEM", config: dict[str, Any] | None = None) -> None:
        super().__init__(source_id=source_id, name=name, config=config)
        self.endpoint = (self.config.get("endpoint") or self.config.get("base_url") or "").rstrip("/")
        self.api_key_var = self.config.get("api_key_env_var") or "WAZUH_API_KEY"
        self.verify_ssl = bool(self.config.get("verify_ssl", False))
        self.timeout = float(self.config.get("timeout_seconds", 5.0))

    def _get_api_key(self) -> str | None:
        return os.environ.get(self.api_key_var)

    def test_connection(self) -> dict[str, Any]:
        """Verify reachability and authentication to Wazuh SIEM API."""
        start = time.time()
        api_key = self._get_api_key()

        if not self.endpoint:
            return {
                "success": False,
                "status": "unconfigured",
                "latency_ms": 0.0,
                "message": "Wazuh SIEM endpoint not configured. Specify 'endpoint' in source config.",
                "details": {"endpoint_configured": False, "credential_configured": bool(api_key), "is_mock": False},
            }

        if not api_key:
            return {
                "success": False,
                "status": "unconfigured",
                "latency_ms": 0.0,
                "message": f"Wazuh SIEM API key missing from environment variable '{self.api_key_var}'.",
                "details": {"endpoint": self.endpoint, "credential_configured": False, "is_mock": False},
            }

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        url = f"{self.endpoint}/manager/status"
        try:
            with httpx.Client(verify=self.verify_ssl, timeout=self.timeout) as client:
                resp = client.get(url, headers=headers)
                latency = round((time.time() - start) * 1000, 2)
                if resp.status_code in (200, 201):
                    return {
                        "success": True,
                        "status": "connected",
                        "latency_ms": latency,
                        "message": f"Successfully connected to Wazuh SIEM at {self.endpoint}.",
                        "details": {"endpoint": self.endpoint, "status_code": resp.status_code, "is_mock": False},
                    }
                return {
                    "success": False,
                    "status": "unavailable",
                    "latency_ms": latency,
                    "message": f"Wazuh SIEM returned HTTP {resp.status_code}.",
                    "details": {"endpoint": self.endpoint, "status_code": resp.status_code, "is_mock": False},
                }
        except httpx.TimeoutException:
            return {
                "success": False,
                "status": "unavailable",
                "latency_ms": round((time.time() - start) * 1000, 2),
                "message": f"Connection to Wazuh SIEM timed out after {self.timeout}s.",
                "details": {"endpoint": self.endpoint, "timeout": self.timeout, "is_mock": False},
            }
        except Exception as e:
            return {
                "success": False,
                "status": "unavailable",
                "latency_ms": round((time.time() - start) * 1000, 2),
                "message": f"Failed to connect to Wazuh SIEM: {str(e)}",
                "details": {"endpoint": self.endpoint, "error": str(e), "is_mock": False},
            }

    def fetch_data(self) -> dict[str, Any]:
        """Fetch security events and active alerts from Wazuh manager."""
        api_key = self._get_api_key()
        if not self.endpoint or not api_key:
            return {
                "raw_records": [],
                "metadata": {
                    "source_name": self.name,
                    "records_count": 0,
                    "status": "unconfigured",
                    "is_mock": False,
                    "message": "Wazuh adapter is unconfigured; live fetch skipped.",
                },
            }

        headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
        url = f"{self.endpoint}/security/alerts"
        try:
            with httpx.Client(verify=self.verify_ssl, timeout=self.timeout) as client:
                resp = client.get(url, headers=headers, params={"limit": 50})
                if resp.status_code == 200:
                    data = resp.json().get("data", {}).get("affected_items", [])
                    return {
                        "raw_records": data,
                        "metadata": {"source_name": self.name, "records_count": len(data), "is_mock": False, "data_label": "observed"},
                    }
        except Exception:
            pass

        return {
            "raw_records": [],
            "metadata": {"source_name": self.name, "records_count": 0, "status": "unavailable", "is_mock": False},
        }

    def normalize_data(self, raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Map Wazuh alert records into standardized NormalizedSecurityRecord dictionaries."""
        records = raw_data.get("raw_records", [])
        normalized = []
        for r in records:
            alert_id = str(r.get("id") or r.get("_id") or f"WZ-{time.time_ns()}")
            rule = r.get("rule", {})
            rule_level = rule.get("level", 5)
            sev = "critical" if rule_level >= 12 else ("high" if rule_level >= 8 else ("medium" if rule_level >= 4 else "low"))
            agent = r.get("agent", {})
            asset_id = str(agent.get("id") or agent.get("name") or "AST-UNKNOWN")

            rec = NormalizedSecurityRecord(
                event_id=alert_id,
                source_id=self.source_id,
                source_type=self.source_type.value,
                event_type="security_alert",
                severity=sev,
                title=rule.get("description", "Wazuh Security Event"),
                description=f"Rule {rule.get('id', 'N/A')}: {rule.get('description', '')}",
                entity_type="asset",
                entity_id=asset_id,
                data_label="observed",
                is_mock=False,
                attributes={"rule_id": rule.get("id"), "agent": agent},
            )
            normalized.append(rec.to_dict())
        return normalized

