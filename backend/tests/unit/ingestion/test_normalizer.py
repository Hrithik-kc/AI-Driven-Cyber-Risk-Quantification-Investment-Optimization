"""Unit tests for ingestion data normalizer (FR-03)."""

import pytest
from datetime import datetime, timezone
from backend.app.ingestion.normalizer import (
    normalize_boolean,
    normalize_whitespace,
    normalize_iso_date,
    normalize_controlled_value,
    RowNormalizer,
)


def test_normalize_boolean_valid_variants():
    assert normalize_boolean("true") is True
    assert normalize_boolean("TRUE") is True
    assert normalize_boolean("yes") is True
    assert normalize_boolean("YES") is True
    assert normalize_boolean("1") is True
    assert normalize_boolean("false") is False
    assert normalize_boolean("FALSE") is False
    assert normalize_boolean("no") is False
    assert normalize_boolean("NO") is False
    assert normalize_boolean("0") is False


def test_normalize_boolean_invalid():
    with pytest.raises(ValueError) as exc:
        normalize_boolean("maybe")
    assert "Invalid boolean" in str(exc.value)


def test_normalize_whitespace():
    assert normalize_whitespace("  hello world  ") == "hello world"
    assert normalize_whitespace("   ") == ""


def test_normalize_iso_date_valid():
    dt = normalize_iso_date("2026-10-15T10:00:00Z")
    assert dt.year == 2026
    assert dt.month == 10
    assert dt.tzinfo is not None

    dt2 = normalize_iso_date("2026-10-15 10:00:00")
    assert dt2.year == 2026
    assert dt2.tzinfo == timezone.utc


def test_normalize_iso_date_invalid():
    with pytest.raises(ValueError):
        normalize_iso_date("not-a-date")


def test_normalize_controlled_value():
    allowed = ["server", "workstation", "database"]
    res, changed = normalize_controlled_value("  SERVER  ", allowed)
    assert res == "server"
    assert changed is True

    # Invalid value returns None
    invalid_res, _ = normalize_controlled_value("mainframe", allowed)
    assert invalid_res is None


def test_row_normalizer_warning_accumulation():
    normalizer = RowNormalizer()
    val = normalizer.clean_string("  Trimmed Value  ", col="name")
    assert val == "Trimmed Value"
    assert normalizer.normalization_counts.get("whitespace_trimmed", 0) > 0

