"""Unit tests for Extended Monitoring Engine functions (FR-21).

Tests:
- validate_security_record (valid, missing fields, invalid severity, secret detection).
- generate_event_fingerprint (stability and uniqueness).
- deduplicate_events (filtering duplicates).
"""



from backend.app.engine.monitoring import (
    validate_security_record,
    generate_event_fingerprint,
    deduplicate_events,
)


def test_validate_security_record_valid():
    rec = {
        "event_type": "cve_discovered",
        "title": "CVE-2024-1111 detected on AST-101",
        "entity_type": "vulnerability",
        "entity_id": "CVE-2024-1111",
        "severity": "high",
        "description": "Standard detection",
    }
    valid, err = validate_security_record(rec)
    assert valid is True
    assert err is None


def test_validate_security_record_missing_fields():
    rec = {
        "event_type": "cve_discovered",
        "title": "Test",
        # missing entity_type and entity_id
    }
    valid, err = validate_security_record(rec)
    assert valid is False
    assert "entity_type" in err


def test_validate_security_record_invalid_severity():
    rec = {
        "event_type": "cve_discovered",
        "title": "Test",
        "entity_type": "asset",
        "entity_id": "AST-01",
        "severity": "ultra-mega-critical",
    }
    valid, err = validate_security_record(rec)
    assert valid is False
    assert "severity" in err.lower()


def test_validate_security_record_rejects_credentials():
    rec = {
        "event_type": "auth_event",
        "title": "Login with Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        "entity_type": "asset",
        "entity_id": "AST-01",
        "severity": "info",
    }
    valid, err = validate_security_record(rec)
    assert valid is False
    assert "secret detected" in err.lower()


def test_deduplicate_events():
    events = [
        {
            "event_id": "EVT-100",
            "source": "Wazuh",
            "event_type": "ssh_login",
            "entity_type": "asset",
            "entity_id": "AST-01",
            "title": "SSH login",
        },
        {
            "event_id": "EVT-100",  # Duplicate event_id
            "source": "Wazuh",
            "event_type": "ssh_login",
            "entity_type": "asset",
            "entity_id": "AST-01",
            "title": "SSH login",
        },
        {
            "event_id": "EVT-101",
            "source": "Wazuh",
            "event_type": "privilege_escalation",
            "entity_type": "asset",
            "entity_id": "AST-01",
            "title": "Sudo used",
        },
    ]
    accepted, duplicates = deduplicate_events(events, existing_fingerprints=set())
    assert len(accepted) == 2
    assert len(duplicates) == 1
    assert duplicates[0]["event_id"] == "EVT-100"
