"""Data cleaning and normalization helpers (FR-03).

Pure functions only. No FastAPI or SQLAlchemy imports allowed here.
Per PRD & rules:
- Trim whitespace, strip BOM, normalize booleans, ISO-8601 UTC dates, and casing.
- Track counts of normalized values.
- Never guess a missing value.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

TRUTHY_VALUES = {"true", "yes", "1", "t", "y"}
FALSY_VALUES = {"false", "no", "0", "f", "n"}


def normalize_whitespace(val: Any) -> str:
    """Trim leading and trailing whitespace and handle None safely."""
    if val is None:
        return ""
    return str(val).strip()


def normalize_boolean(val: Any) -> bool:
    """Normalize boolean strings (true/false/yes/no/1/0, case-insensitive)."""
    s = normalize_whitespace(val).lower()
    if s in TRUTHY_VALUES:
        return True
    if s in FALSY_VALUES:
        return False
    raise ValueError(f"Invalid boolean value: '{val}'. Expected true/false, yes/no, 1/0.")


def normalize_iso_date(val: Any) -> datetime:
    """Parse ISO-8601 date or datetime and ensure UTC timezone."""
    s = normalize_whitespace(val)
    if not s:
        raise ValueError("Empty date string")

    # Replace Z with +00:00 for fromisoformat compatibility
    clean_s = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(clean_s)
    except ValueError:
        # Fallback to date only (YYYY-MM-DD)
        dt = datetime.strptime(s.split("T")[0].split(" ")[0], "%Y-%m-%d")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def normalize_controlled_value(
    val: Any,
    allowed_values: list[str],
) -> tuple[str | None, bool]:
    """Match value against allowed values (case-insensitively) and return canonical form.

    Returns (canonical_form, was_casing_or_space_altered).
    """
    s = normalize_whitespace(val)
    if not s:
        return None, False

    lookup = {item.lower(): item for item in allowed_values}
    canonical = lookup.get(s.lower())
    if canonical is None:
        return None, False

    was_changed = (canonical != s)
    return canonical, was_changed


class RowNormalizer:
    """Tracks normalization events across processed rows."""

    def __init__(self) -> None:
        self.normalization_counts: dict[str, int] = {}

    def clean_string(self, val: Any, col: str = "") -> str:
        raw = "" if val is None else str(val)
        cleaned = raw.strip()
        if raw != cleaned:
            self.normalization_counts["whitespace_trimmed"] = (
                self.normalization_counts.get("whitespace_trimmed", 0) + 1
            )
        return cleaned

    def clean_boolean(self, val: Any) -> bool:
        res = normalize_boolean(val)
        self.normalization_counts["booleans_normalized"] = (
            self.normalization_counts.get("booleans_normalized", 0) + 1
        )
        return res
