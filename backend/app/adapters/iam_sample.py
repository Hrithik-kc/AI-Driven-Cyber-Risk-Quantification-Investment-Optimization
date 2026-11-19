"""Sample IAM Adapter (FR-22).

Simulates external Identity & Access Management (IAM) posture integration
(e.g., Okta, Entra ID, Keycloak). Clearly labeled as SIMULATED / MOCK.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from backend.app.adapters.base import SourceAdapter, SourceType, NormalizedSecurityRecord


class IamSampleAdapter(SourceAdapter):
    """Simulated IAM adapter for identity governance, MFA posture, and account anomalies."""

    is_mock: bool = True
    source_type: SourceType = SourceType.IAM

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
            "message": f"[MOCK] Successfully connected to IAM tenant at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        """Fetch simulated raw IAM audit events."""
        now = datetime.now(timezone.utc)
        raw_events = [
            {
                "iam_event_id": f"IAM-{self.source_id}-001",
                "finding_type": "Privileged Account Lacks MFA",
                "risk_rating": "critical",
                "identity": "admin.finops@corp.internal",
                "associated_asset": "AST-101",
                "details": "Administrator account with financial database access does not have hardware MFA enforced.",
                "timestamp": now.isoformat(),
            },
            {
                "iam_event_id": f"IAM-{self.source_id}-002",
                "finding_type": "Dormant High-Privilege Service Account",
                "risk_rating": "medium",
                "identity": "svc-backup-legacy",
                "associated_asset": "AST-102",
                "details": "Service account with write permissions has had no authenticated activity for >90 days.",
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
        """Normalize raw IAM events into platform standard records."""
        normalized: list[dict[str, Any]] = []
        raw_records = raw_data.get("raw_records", [])

        sev_map = {
            "critical": "critical",
            "high": "high",
            "medium": "medium",
            "low": "low",
        }

        for r in raw_records:
            sev = sev_map.get(str(r.get("risk_rating", "")).lower(), "medium")
            record = NormalizedSecurityRecord(
                event_id=str(r.get("iam_event_id")),
                source_id=self.source_id,
                source_type=self.source_type.value,
                event_type="iam_posture_finding",
                severity=sev,
                title=str(r.get("finding_type")),
                description=str(r.get("details")),
                entity_type="asset",
                entity_id=str(r.get("associated_asset", "GLOBAL")),
                data_label="simulated",
                is_mock=True,
                attributes={"identity": r.get("identity")},
            )
            normalized.append(record.to_dict())

        return normalized
