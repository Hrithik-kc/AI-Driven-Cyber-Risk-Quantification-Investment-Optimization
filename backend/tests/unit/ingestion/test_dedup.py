"""Unit tests for deduplication and versioning helpers (FR-03, FR-04)."""

import pytest
from backend.app.ingestion.dedup import (
    compute_file_sha256,
    check_in_file_duplicate_keys,
    sanitize_upload_filename,
)


def test_compute_file_sha256():
    data = b"asset_id,asset_type\nAST-1,server\n"
    digest = compute_file_sha256(data)
    assert isinstance(digest, str)
    assert len(digest) == 64


def test_check_in_file_duplicate_keys():
    records = [
        {"asset_id": "AST-1", "name": "Server 1"},
        {"asset_id": "AST-2", "name": "Server 2"},
        {"asset_id": "AST-1", "name": "Server 1 duplicate"},
    ]
    errs = check_in_file_duplicate_keys(records, key_fields=["asset_id"])
    assert len(errs) == 1
    assert errs[0].code == "DUPLICATE_KEY_IN_FILE"
    assert "AST-1" in errs[0].message


def test_sanitize_upload_filename():
    dangerous = "../../etc/passwd.csv"
    clean = sanitize_upload_filename(dangerous)
    assert ".." not in clean
    assert "/" not in clean
    assert "\\" not in clean
    assert clean.endswith(".csv")

