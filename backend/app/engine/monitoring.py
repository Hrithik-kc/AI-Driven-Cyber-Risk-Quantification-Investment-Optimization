"""Continuous Security Monitoring Engine (FR-21).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Provides rule evaluation, alert classification, fingerprint generation for
deduplication, and event severity scoring.
"""

from __future__ import annotations

import hashlib
from typing import Any


def generate_alert_fingerprint(
    entity_type: str,
    entity_id: str,
    alert_type: str,
) -> str:
    """Generate a deterministic SHA-256 fingerprint for deduplicating open alerts."""
    raw = f"{entity_type.strip().lower()}:{entity_id.strip()}:{alert_type.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def evaluate_vulnerability_risk(
    cve_id: str,
    cvss_score: float | None,
    is_kev: bool,
    asset_criticality: str = "Medium",
    internet_exposed: bool = False,
) -> dict[str, Any] | None:
    """Evaluate whether a vulnerability finding warrants an active security alert.

    Returns alert configuration dictionary if threshold is exceeded, else None.
    """
    cvss = cvss_score or 0.0

    # Rule 1: CISA KEV on internet-exposed or critical asset -> CRITICAL
    if is_kev and (internet_exposed or asset_criticality == "Critical"):
        return {
            "alert_type": "active_kev_critical_exposure",
            "severity": "critical",
            "title": f"Critical Exposure: Active KEV Exploit {cve_id}",
            "message": (
                f"Vulnerability {cve_id} is in the CISA Known Exploited Vulnerabilities (KEV) catalog "
                f"and present on an internet-exposed or critical asset (Criticality: {asset_criticality}). Immediate remediation required."
            ),
        }

    # Rule 2: CISA KEV general -> HIGH
    if is_kev:
        return {
            "alert_type": "active_kev_exploit",
            "severity": "high",
            "title": f"Known Exploited Vulnerability: {cve_id}",
            "message": f"Vulnerability {cve_id} is actively exploited in the wild (CISA KEV catalog).",
        }

    # Rule 3: CVSS >= 9.0 (Critical CVSS) -> HIGH (or CRITICAL if exposed)
    if cvss >= 9.0:
        sev = "critical" if internet_exposed else "high"
        return {
            "alert_type": "critical_cvss_vulnerability",
            "severity": sev,
            "title": f"Critical Severity CVE: {cve_id} (CVSS {cvss})",
            "message": f"Vulnerability {cve_id} has a CVSS base score of {cvss}. Internet exposed: {internet_exposed}.",
        }

    # Rule 4: CVSS >= 7.0 and internet-exposed -> MEDIUM
    if cvss >= 7.0 and internet_exposed:
        return {
            "alert_type": "high_cvss_exposed_asset",
            "severity": "medium",
            "title": f"Exposed Asset Vulnerability: {cve_id} (CVSS {cvss})",
            "message": f"High severity vulnerability on internet-facing asset.",
        }

    return None


def evaluate_freshness_status(
    hours_since_last_ingestion: float,
    stale_threshold_hours: float = 168.0,  # 7 days
) -> dict[str, Any] | None:
    """Evaluate whether a data source has become stale and warrants an alert."""
    if hours_since_last_ingestion > stale_threshold_hours:
        days = round(hours_since_last_ingestion / 24, 1)
        return {
            "alert_type": "stale_data_source",
            "severity": "medium" if days < 14 else "high",
            "title": "Data Source Ingestion Stale",
            "message": f"Source has not successfully synchronized in {days} days (threshold: {stale_threshold_hours / 24:.0f} days).",
        }
    return None
