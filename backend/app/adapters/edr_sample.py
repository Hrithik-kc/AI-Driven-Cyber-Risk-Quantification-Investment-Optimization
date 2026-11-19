"""Sample EDR Adapter (FR-22).

Simulates external Endpoint Detection and Response (EDR) telemetry
(e.g., CrowdStrike Falcon, SentinelOne, Defender for Endpoint). Clearly labeled as SIMULATED / MOCK.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from backend.app.adapters.base import SourceAdapter, SourceType, NormalizedSecurityRecord


class EdrSampleAdapter(SourceAdapter):
    """Simulated EDR adapter for endpoint threat detection and vulnerability discovery."""

    is_mock: bool = True
    source_type: SourceType = SourceType.EDR

    def test_connection(self) -> dict[str, Any]:
        start = time.time()
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        api_key_var = self.config.get("api_key_env_var")
        has_key = bool(self.get_credential("api_key_env_var")) if api_key_var else True

        latency_ms = round((time.time() - start) * 1000 + 22.0, 2)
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
            "message": f"[MOCK] Successfully connected to EDR API gateway at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        """Fetch simulated raw EDR detections and vulnerability telemetry."""
        now = datetime.now(timezone.utc)
        raw_events = [
            {
                "detection_id": f"EDR-{self.source_id}-001",
                "detection_name": "Ransomware Behavioral Heuristic Quarantined",
                "severity": "critical",
                "endpoint_hostname": "AST-101",
                "file_path": "C:\\Windows\\Temp\\crypt_helper.exe",
                "technique": "T1486 Data Encrypted for Impact",
                "cve_ref": "CVE-2024-21413",
                "summary": "Malicious payload exhibiting mass shadow copy deletion and file encryption behavior was quarantined.",
                "timestamp": now.isoformat(),
            },
            {
                "detection_id": f"EDR-{self.source_id}-002",
                "detection_name": "Outdated Kernel Exploit Vulnerability Detected",
                "severity": "high",
                "endpoint_hostname": "AST-103",
                "file_path": None,
                "technique": "T1068 Exploitation for Privilege Escalation",
                "cve_ref": "CVE-2024-38077",
                "summary": "Endpoint missing critical security patch vulnerable to remote code execution.",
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
        """Normalize raw EDR detections into platform security records."""
        normalized: list[dict[str, Any]] = []
        raw_records = raw_data.get("raw_records", [])

        sev_map = {
            "critical": "critical",
            "high": "high",
            "medium": "medium",
            "low": "low",
        }

        for r in raw_records:
            sev = sev_map.get(str(r.get("severity", "")).lower(), "medium")
            cve_ref = r.get("cve_ref")
            record = NormalizedSecurityRecord(
                event_id=str(r.get("detection_id")),
                source_id=self.source_id,
                source_type=self.source_type.value,
                event_type="edr_detection",
                severity=sev,
                title=str(r.get("detection_name")),
                description=str(r.get("summary")),
                entity_type="asset",
                entity_id=str(r.get("endpoint_hostname", "UNKNOWN")),
                data_label="simulated",
                is_mock=True,
                attributes={
                    "file_path": r.get("file_path"),
                    "technique": r.get("technique"),
                    "cve_id": cve_ref,
                },
            )
            normalized.append(record.to_dict())

        return normalized
