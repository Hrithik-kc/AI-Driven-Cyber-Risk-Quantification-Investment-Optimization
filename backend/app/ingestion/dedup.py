"""Duplicate detection and versioning helpers (FR-03, FR-04).

Pure functions only. No FastAPI or SQLAlchemy imports allowed here.
Per PRD & rules:
- Duplicate keys inside a file are errors.
- Files with the same SHA-256 and dataset_type return duplicate_dataset.
- Same keys with different content creates dataset_version + 1 and marks previous version superseded.
- Block path traversal when constructing raw storage paths.
"""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue


def compute_file_sha256(content_bytes: bytes) -> str:
    """Compute standard SHA-256 hex digest of file bytes."""
    hasher = hashlib.sha256()
    hasher.update(content_bytes)
    return hasher.hexdigest()


def sanitize_upload_filename(raw_filename: str) -> str:
    """Sanitize client-supplied filename to prevent directory traversal and injection attacks."""
    if not raw_filename:
        return "upload.csv"

    # Strip null bytes and normalize separators
    sanitized = raw_filename.replace("\x00", "").replace("\\", "/")

    # Strip directory components (both Unix and Windows separators)
    base = os.path.basename(sanitized)

    # Remove any dangerous characters, keep alphanumeric, dots, underscores, dashes
    clean = re.sub(r"[^a-zA-Z0-9_.-]", "_", base)

    # Remove leading dots or parent-dir sequences to prevent hidden files or traversal remnants
    clean = clean.lstrip(".")

    # Ensure it ends with .csv
    if not clean.lower().endswith(".csv"):
        clean += ".csv"

    # Final guard: if filename was only dots or whitespace, fall back to upload.csv
    if not clean or clean.lower() == ".csv":
        return "upload.csv"

    return clean



def check_in_file_duplicate_keys(
    records: list[dict[str, Any]],
    key_fields: list[str],
) -> list[ValidationIssue]:
    """Identify duplicate primary/composite keys within a single CSV upload."""
    errors: list[ValidationIssue] = []
    seen: dict[tuple[Any, ...], int] = {}

    for idx, row in enumerate(records, start=2):
        key = tuple(str(row.get(k, "")).strip().lower() for k in key_fields)
        if any(not part for part in key):
            continue  # missing key is handled by required field check

        if key in seen:
            first_row = seen[key]
            key_repr = ", ".join(f"{k}='{row.get(k)}'" for k in key_fields)
            errors.append(
                ValidationIssue(
                    row_number=idx,
                    column=", ".join(key_fields),
                    value=key_repr,
                    code="DUPLICATE_KEY_IN_FILE",
                    severity="error",
                    message=f"Duplicate key ({key_repr}) at row {idx}; matches row {first_row}.",
                )
            )
        else:
            seen[key] = idx

    return errors
