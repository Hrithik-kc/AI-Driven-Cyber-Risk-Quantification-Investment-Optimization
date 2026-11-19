"""Sample SIEM Adapter (FR-22).

Simulates external Security Information and Event Management (SIEM) integration
(e.g., Wazuh, Splunk, QRadar). Clearly labeled as SIMULATED / MOCK.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from backend.app.adapters.base import SourceAdapter, SourceType, NormalizedSecurityRecord


class SiemSampleAdapter(SourceAdapter):
    """Simulated SIEM adapter for security incident and log telemetry."""

    is_mock: bool = True
    source_type: SourceType = SourceType.SIEM

    def test_connection(self) -> dict[str, Any]:
        start = time.time()
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        api_key_var = self.config.get("api_key_env_var")
        has_key = bool(self.get_credential("api_key_env_var")) if api_key_var else True

        latency_ms = round((time.time() - start) * 1000 + 18.5, 2)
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
            "message": f"[MOCK] Successfully connected to SIEM endpoint at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        """Fetch simulated raw SIEM alerts."""
        now = datetime.now(timezone.utc)
        raw_events = [
            {
                "siem_alert_id": f"SIEM-{self.source_id}-001",
                "rule_name": "Repeated Failed Authentication Anomaly",
                "severity_level": "high",
                "target_host": "AST-101",
                "source_ip": "198.51.100.42",
                "failure_count": 47,
                "message": "Multiple failed SSH root login attempts followed by suspicious session start.",
                "timestamp": now.isoformat(),
            },
            {
                "siem_alert_id": f"SIEM-{self.source_id}-002",
                "rule_name": "Suspicious PowerShell Base64 Encoded Execution",
                "severity_level": "critical",
                "target_host": "AST-102",
                "source_ip": "10.0.4.15",
                "failure_count": 0,
                "message": "Execution of encoded PowerShell command attempting memory dump on critical server.",
                "timestamp": now.isoformat(),
            },
        ]
        return {
            "raw_records": raw_events,
            "metadata": {
                "source_name": self.name,
                "source_type": self.source_type.value,
                "is_mock": True,
                "data_label": "simulated",
                "records_count": len(raw_events),
                "fetched_at": now.isoformat(),
            },
        }

    def normalize_data(self, raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize raw SIEM alerts into standard platform security event records."""
        normalized: list[dict[str, Any]] = []
        raw_records = raw_data.get("raw_records", [])

        sev_map = {
            "critical": "critical",
            "high": "high",
            "medium": "medium",
            "low": "low",
        }

        for r in raw_records:
            sev = sev_map.get(str(r.get("severity_level", "")).lower(), "medium")
            record = NormalizedSecurityRecord(
                event_id=str(r.get("siem_alert_id")),
                source_id=self.source_id,
                source_type=self.source_type.value,
                event_type="siem_alert",
                severity=sev,
                title=str(r.get("rule_name")),
                description=str(r.get("message")),
                entity_type="asset",
                entity_id=str(r.get("target_host", "UNKNOWN")),
                data_label="simulated",
                is_mock=True,
                attributes={
                    "source_ip": r.get("source_ip"),
                    "failure_count": r.get("failure_count"),
                },
            )
            normalized.append(record.to_dict())

        return normalized
