"""Unit tests for row-level declarative schemas (FR-03)."""

from datetime import datetime, timezone, timedelta
from backend.app.ingestion.schemas.assets import AssetSchema
from backend.app.ingestion.schemas.vulnerabilities import VulnerabilitySchema
from backend.app.ingestion.schemas.incident_assumptions import IncidentAssumptionSchema


def test_asset_schema_valid_row():
    schema = AssetSchema()
    row = {
        "asset_id": "AST-001",
        "asset_type": "server",
        "criticality": "Critical",
        "asset_value_inr": "5000000",
        "internet_exposed": "true",
        "source": "AssetManager",
        "source_date": datetime.now(timezone.utc).isoformat(),
    }
    clean_row, errors, warnings = schema.validate_row(row, row_number=2)
    assert len(errors) == 0
    assert clean_row["asset_id"] == "AST-001"
    assert clean_row["asset_value_inr"] == 5000000.0
    assert clean_row["internet_exposed"] is True


def test_asset_schema_invalid_type_and_negative_value():
    schema = AssetSchema()
    row = {
        "asset_id": "AST-002",
        "asset_type": "unknown_device_type",
        "criticality": "SuperImportant",
        "asset_value_inr": "-100",
        "internet_exposed": "maybe",
        "source": "Test",
        "source_date": "2026-10-15T10:00:00Z",
    }
    clean_row, errors, warnings = schema.validate_row(row, row_number=3)
    error_cols = {e.column for e in errors}
    assert "asset_type" in error_cols
    assert "criticality" in error_cols
    assert "asset_value_inr" in error_cols
    assert "internet_exposed" in error_cols


def test_asset_schema_future_date_and_stale_warning():
    schema = AssetSchema()
    future_date = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    row = {
        "asset_id": "AST-003",
        "asset_type": "server",
        "criticality": "High",
        "asset_value_inr": "1000",
        "internet_exposed": "false",
        "source": "Test",
        "source_date": future_date,
    }
    clean_row, errors, warnings = schema.validate_row(row, row_number=4)
    assert any(e.code == "FUTURE_DATE" for e in errors)

    # Stale date (> 168 hours old)
    stale_date = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    row["source_date"] = stale_date
    clean_row2, errors2, warnings2 = schema.validate_row(row, row_number=4)
    assert len(errors2) == 0
    assert any(w.code == "STALE_DATA" for w in warnings2)


def test_vulnerability_schema_valid_and_invalid_cve():
    schema = VulnerabilitySchema()
    valid_row = {
        "cve_id": "CVE-2024-21413",
        "asset_id": "AST-101",
        "cvss_score": "9.8",
        "known_exploited": "true",
        "status": "open",
        "source": "Scanner",
        "source_date": "2026-10-15T10:00:00Z",
    }
    clean_row, errors, warnings = schema.validate_row(valid_row, row_number=2)
    assert len(errors) == 0
    assert clean_row["cvss_score"] == 9.8

    # Invalid CVE format
    bad_cve_row = dict(valid_row, cve_id="INVALID-CVE-FORMAT")
    _, errors_cve, _ = schema.validate_row(bad_cve_row, row_number=3)
    assert any(e.code == "INVALID_CVE_PATTERN" for e in errors_cve)


def test_vulnerability_schema_out_of_range_cvss():
    schema = VulnerabilitySchema()
    bad_cvss_row = {
        "cve_id": "CVE-2024-1234",
        "asset_id": "AST-101",
        "cvss_score": "15.0",
        "known_exploited": "false",
        "status": "open",
        "source": "Scanner",
        "source_date": "2026-10-15T10:00:00Z",
    }
    _, errors, _ = schema.validate_row(bad_cvss_row, row_number=2)
    assert any(e.code == "CVSS_OUT_OF_RANGE" for e in errors)


def test_incident_assumption_schema():
    schema = IncidentAssumptionSchema()
    valid_row = {
        "scenario_id": "SCN-01",
        "event_frequency_per_year": "0.5",
        "loss_magnitude_inr": "5000000",
        "source_or_rationale": "Historical loss data from 2025 incidents",
    }
    clean, errors, warnings = schema.validate_row(valid_row, row_number=2)
    assert len(errors) == 0
    assert clean["event_frequency_per_year"] == 0.5
    assert clean["loss_magnitude_inr"] == 5000000.0

    # Warning for high frequency (> 365)
    high_freq_row = dict(valid_row, event_frequency_per_year="500")
    _, errors_freq, warnings_freq = schema.validate_row(high_freq_row, row_number=3)
    assert len(errors_freq) == 0
    assert any(w.code == "HIGH_FREQUENCY_WARNING" for w in warnings_freq)

    # Missing rationale error
    no_rationale = dict(valid_row, source_or_rationale="")
    _, errors_rat, _ = schema.validate_row(no_rationale, row_number=4)
    assert any(e.code == "MISSING_RATIONALE" for e in errors_rat)

