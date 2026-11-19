"""Continuous Security Monitoring Engine (FR-21).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Provides rule evaluation, alert classification, fingerprint generation for
deduplication, event validation, and severity scoring.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

VALID_SEVERITIES = {"critical", "high", "medium", "low", "info"}
SECRET_REGEX = re.compile(r"(password|bearer\s+[a-zA-Z0-9_\-\.]+|private_key|client_secret)", re.IGNORECASE)


def generate_alert_fingerprint(
    entity_type: str,
    entity_id: str,
    alert_type: str,
) -> str:
    """Generate a deterministic SHA-256 fingerprint for deduplicating open alerts."""
    raw = f"{entity_type.strip().lower()}:{entity_id.strip()}:{alert_type.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def generate_event_fingerprint(event: dict[str, Any]) -> str:
    """Generate a deterministic SHA-256 fingerprint for deduplicating raw monitoring events."""
    event_id = str(event.get("event_id") or "").strip()
    if event_id:
        return hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:32]

    source = str(event.get("source") or "").strip().lower()
    event_type = str(event.get("event_type") or "").strip().lower()
    entity_type = str(event.get("entity_type") or "").strip().lower()
    entity_id = str(event.get("entity_id") or "").strip().lower()
    timestamp = str(event.get("timestamp") or "").strip()
    title = str(event.get("title") or "").strip().lower()

    raw = f"{source}:{event_type}:{entity_type}:{entity_id}:{title}:{timestamp}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def validate_security_record(record: dict[str, Any]) -> tuple[bool, str | None]:
    """Validate incoming security event / finding record.

    Ensures mandatory fields exist, severity is valid, and no raw credentials/secrets leak.

    Returns
    -------
    tuple[bool, str | None]
        (is_valid, rejection_reason)
    """
    if not isinstance(record, dict):
        return False, "Record must be a dictionary"

    event_type = record.get("event_type")
    if not event_type or not str(event_type).strip():
        return False, "Missing required field 'event_type'"

    title = record.get("title")
    if not title or not str(title).strip():
        return False, "Missing required field 'title'"

    entity_type = record.get("entity_type")
    if not entity_type or not str(entity_type).strip():
        return False, "Missing required field 'entity_type'"

    entity_id = record.get("entity_id")
    if entity_id is None or not str(entity_id).strip():
        return False, "Missing required field 'entity_id'"

    severity = str(record.get("severity", "info")).strip().lower()
    if severity not in VALID_SEVERITIES:
        return False, f"Invalid severity '{severity}'. Must be one of {sorted(VALID_SEVERITIES)}"

    # Check for accidental secret leakage in text fields
    for field in ("title", "description", "old_value", "new_value"):
        val = str(record.get(field) or "")
        if SECRET_REGEX.search(val):
            return False, f"Potential credential or secret detected in field '{field}'"

    return True, None


def deduplicate_events(
    events: list[dict[str, Any]],
    existing_fingerprints: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Filter out duplicate events based on fingerprint and existing fingerprints set.

    Returns
    -------
    tuple[list[dict], list[dict]]
        (accepted_events, duplicate_events)
    """
    accepted: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    seen: set[str] = set(existing_fingerprints)

    for ev in events:
        fp = generate_event_fingerprint(ev)
        if fp in seen:
            duplicates.append(ev)
        else:
            seen.add(fp)
            ev_with_fp = dict(ev)
            ev_with_fp["fingerprint"] = fp
            accepted.append(ev_with_fp)

    return accepted, duplicates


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
