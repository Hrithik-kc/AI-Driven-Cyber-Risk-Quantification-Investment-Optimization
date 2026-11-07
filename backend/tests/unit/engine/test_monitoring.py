"""Unit tests for Monitoring Engine (FR-21).

Tests pure mathematical/rule logic: deterministic fingerprinting,
vulnerability risk evaluation (KEV, CVSS, exposure), and data source freshness evaluation.
"""

import pytest
from backend.app.engine.monitoring import (
    evaluate_freshness_status,
    evaluate_vulnerability_risk,
    generate_alert_fingerprint,
)


def test_generate_alert_fingerprint_deterministic():
    """Same input produces exact same 32-char hex fingerprint."""
    fp1 = generate_alert_fingerprint("vulnerability", "CVE-2024-1234", "active_kev")
    fp2 = generate_alert_fingerprint("vulnerability", "CVE-2024-1234", "active_kev")
    assert fp1 == fp2
    assert len(fp1) == 32


def test_generate_alert_fingerprint_case_insensitive():
    """Entity type and alert type normalize to lower-case."""
    fp1 = generate_alert_fingerprint("VULNERABILITY", "CVE-2024-1234", "ACTIVE_KEV")
    fp2 = generate_alert_fingerprint("vulnerability", "CVE-2024-1234", "active_kev")
    assert fp1 == fp2


def test_evaluate_vulnerability_risk_kev_critical_exposed():
    """Active KEV on internet exposed or critical asset -> critical alert."""
    alert = evaluate_vulnerability_risk(
        cve_id="CVE-2023-38606",
        cvss_score=8.5,
        is_kev=True,
        asset_criticality="Critical",
        internet_exposed=True,
    )
    assert alert is not None
    assert alert["severity"] == "critical"
    assert alert["alert_type"] == "active_kev_critical_exposure"
    assert "CVE-2023-38606" in alert["title"]


def test_evaluate_vulnerability_risk_kev_standard():
    """Active KEV on non-exposed, medium asset -> high alert."""
    alert = evaluate_vulnerability_risk(
        cve_id="CVE-2023-1111",
        cvss_score=6.0,
        is_kev=True,
        asset_criticality="Medium",
        internet_exposed=False,
    )
    assert alert is not None
    assert alert["severity"] == "high"
    assert alert["alert_type"] == "active_kev_exploit"


def test_evaluate_vulnerability_risk_critical_cvss():
    """CVSS >= 9.0 generates critical if exposed, else high."""
    alert_internal = evaluate_vulnerability_risk(
        cve_id="CVE-2023-9999",
        cvss_score=9.8,
        is_kev=False,
        asset_criticality="High",
        internet_exposed=False,
    )
    assert alert_internal is not None
    assert alert_internal["severity"] == "high"

    alert_exposed = evaluate_vulnerability_risk(
        cve_id="CVE-2023-9999",
        cvss_score=9.8,
        is_kev=False,
        asset_criticality="High",
        internet_exposed=True,
    )
    assert alert_exposed is not None
    assert alert_exposed["severity"] == "critical"


def test_evaluate_vulnerability_risk_low_no_alert():
    """Low CVSS without KEV produces no alert."""
    alert = evaluate_vulnerability_risk(
        cve_id="CVE-2024-0001",
        cvss_score=3.2,
        is_kev=False,
        asset_criticality="Low",
        internet_exposed=False,
    )
    assert alert is None


def test_evaluate_freshness_status():
    """Hours exceeding threshold returns stale alert, otherwise None."""
    # Under 7 days (e.g. 24 hours): fresh
    assert evaluate_freshness_status(24.0, stale_threshold_hours=168.0) is None

    # Over 7 days (e.g. 200 hours): medium stale
    alert_med = evaluate_freshness_status(200.0, stale_threshold_hours=168.0)
    assert alert_med is not None
    assert alert_med["severity"] == "medium"
    assert alert_med["alert_type"] == "stale_data_source"

    # Over 14 days (e.g. 400 hours): high stale
    alert_high = evaluate_freshness_status(400.0, stale_threshold_hours=168.0)
    assert alert_high is not None
    assert alert_high["severity"] == "high"

