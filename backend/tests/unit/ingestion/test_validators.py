"""Unit tests for CSV file-level and content validators (FR-03, FR-19)."""

import os
import pytest
from backend.app.ingestion.validators import (
    validate_file_metadata,
    validate_file_bytes,
    detect_secrets_in_headers,
    detect_secrets_in_records,
    check_forbidden_unit_columns,
    check_duplicate_headers,
)
from backend.app.ingestion.schemas.base import ValidationIssue


def test_validate_file_metadata_extension_and_content_type():
    # Valid
    valid_err = validate_file_metadata("assets.csv", "text/csv")
    assert valid_err is None

    # Invalid extension
    err_ext = validate_file_metadata("assets.exe", "text/csv")
    assert err_ext is not None
    assert err_ext.code == "INVALID_EXTENSION"

    # Invalid content-type
    err_ct = validate_file_metadata("assets.csv", "application/x-msdownload")
    assert err_ct is not None
    assert err_ct.code == "INVALID_CONTENT_TYPE"


def test_validate_file_bytes_empty_and_header_only():
    # Empty
    empty_res = validate_file_bytes(b"", max_mb=10)
    assert empty_res.is_valid is False
    assert any(e.code == "EMPTY_FILE" for e in empty_res.errors)

    # Header-only
    header_only_bytes = b"asset_id,asset_type,criticality\n"
    ho_res = validate_file_bytes(header_only_bytes, max_mb=10)
    assert ho_res.is_valid is False
    assert any(e.code == "HEADER_ONLY_FILE" for e in ho_res.errors)


def test_validate_file_bytes_oversized():
    # Size exceeds max_mb
    small_limit_bytes = b"a" * (2 * 1024 * 1024)  # 2MB
    res = validate_file_bytes(small_limit_bytes, max_mb=1)  # Limit 1MB
    assert res.is_valid is False
    assert any(e.code == "FILE_OVERSIZED" for e in res.errors)


def test_validate_file_bytes_invalid_utf8():
    # Invalid UTF-8 sequence
    bad_bytes = b"\xff\xfe\x00\x00\x80\x90random bytes"
    res = validate_file_bytes(bad_bytes, max_mb=10)
    assert res.is_valid is False
    assert any(e.code == "ENCODING_ERROR" for e in res.errors)


def test_check_duplicate_headers():
    headers = ["asset_id", "asset_type", "asset_id"]
    errs = check_duplicate_headers(headers)
    assert len(errs) > 0
    assert errs[0].code == "DUPLICATE_HEADER"
    assert "asset_id" in errs[0].message


def test_detect_secrets_in_headers():
    headers = ["asset_id", "api_key", "password", "token", "my_secret"]
    errs = detect_secrets_in_headers(headers)
    assert len(errs) == 4
    codes = {e.code for e in errs}
    assert "SUSPECTED_SECRET_HEADER" in codes


def test_detect_secrets_in_records():
    records = [
        {"scenario_id": "SCN-1", "notes": "normal text"},
        {"scenario_id": "SCN-2", "notes": "-----BEGIN RSA PRIVATE KEY-----\nMIIE..."},
    ]
    errs = detect_secrets_in_records(records)
    assert len(errs) == 1
    assert errs[0].code == "SECRET_CONTENT_DETECTED"
    # Never echo the secret
    assert "BEGIN RSA PRIVATE KEY" not in errs[0].value


def test_check_forbidden_unit_columns():
    headers = ["scenario_id", "loss_magnitude_usd", "frequency_per_month"]
    errs = check_forbidden_unit_columns(headers)
    assert len(errs) == 2
    assert any("currency" in e.message.lower() for e in errs)
    assert any("frequency" in e.message.lower() for e in errs)

