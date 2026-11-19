"""Sample CSPM Adapter (FR-22).

Simulates external Cloud Security Posture Management (CSPM) integration
(e.g., AWS Security Hub, Microsoft Defender for Cloud, Prisma Cloud, Wiz). Clearly labeled as SIMULATED / MOCK.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

from backend.app.adapters.base import SourceAdapter, SourceType, NormalizedSecurityRecord


class CspmSampleAdapter(SourceAdapter):
    """Simulated CSPM adapter for cloud infrastructure configuration audits and compliance gaps."""

    is_mock: bool = True
    source_type: SourceType = SourceType.CSPM

    def test_connection(self) -> dict[str, Any]:
        start = time.time()
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        api_key_var = self.config.get("api_key_env_var")
        has_key = bool(self.get_credential("api_key_env_var")) if api_key_var else True

        latency_ms = round((time.time() - start) * 1000 + 20.0, 2)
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
            "message": f"[MOCK] Successfully authenticated with CSPM tenant at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "is_mock": True,
                "data_label": "simulated",
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        """Fetch simulated raw CSPM misconfiguration findings."""
        now = datetime.now(timezone.utc)
        raw_events = [
            {
                "finding_id": f"CSPM-{self.source_id}-001",
                "policy_title": "Cloud Storage Bucket Publicly Readable",
                "compliance_status": "FAILED",
                "severity": "critical",
                "resource_arn": "arn:aws:s3:::corp-payment-logs-prod",
                "associated_asset": "AST-101",
                "description": "S3 bucket containing sensitive application logs allows public anonymous read access via bucket policy.",
                "remediation": "Apply AWS S3 Block Public Access setting immediately.",
                "timestamp": now.isoformat(),
            },
            {
                "finding_id": f"CSPM-{self.source_id}-002",
                "policy_title": "Security Group Ingress Allows All Ports from 0.0.0.0/0",
                "compliance_status": "FAILED",
                "severity": "high",
                "resource_arn": "sg-0192837482910a",
                "associated_asset": "AST-102",
                "description": "Default VPC security group has ingress rule with CIDR 0.0.0.0/0 on sensitive ports.",
                "remediation": "Restrict security group ingress rules to authorized corporate subnets.",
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
        """Normalize raw CSPM findings into platform security records."""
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
            record = NormalizedSecurityRecord(
                event_id=str(r.get("finding_id")),
                source_id=self.source_id,
                source_type=self.source_type.value,
                event_type="cspm_misconfiguration",
                severity=sev,
                title=str(r.get("policy_title")),
                description=str(r.get("description")),
                entity_type="asset",
                entity_id=str(r.get("associated_asset", "CLOUD-ROOT")),
                data_label="simulated",
                is_mock=True,
                attributes={
                    "resource_arn": r.get("resource_arn"),
                    "remediation": r.get("remediation"),
                },
            )
            normalized.append(record.to_dict())

        return normalized
