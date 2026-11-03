"""Generic CSV validation helpers and file-level checks (FR-03, FR-19).

Pure functions only. No FastAPI or SQLAlchemy imports allowed here.
Per PRD & rules:
- Reject wrong extension or content type, executable or unsupported types.
- Check empty file, header-only file, size over MAX_UPLOAD_MB (default 10).
- Ensure valid UTF-8 (accept UTF-8 BOM).
- Check duplicate header names, secret-looking headers or private-key cells.
- Reject columns implying other currencies (_usd) or non-annual frequencies (_per_month).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue

SECRET_HEADER_PATTERN = re.compile(
    r"(password|secret|token|api[_-]?key|private[_-]?key|credential|auth[_-]?key)",
    re.IGNORECASE,
)
PRIVATE_KEY_BLOCK_PATTERN = re.compile(
    r"-----BEGIN\s+([A-Z0-9_\s]+)?PRIVATE\s+KEY-----",
    re.IGNORECASE,
)
FORBIDDEN_CURRENCY_PATTERN = re.compile(r"(_usd|_eur|_gbp|_aud|_cad)$", re.IGNORECASE)
FORBIDDEN_FREQ_PATTERN = re.compile(r"(_per_month|_per_day|_per_hour|_per_week)$", re.IGNORECASE)


@dataclass
class FileValidationResult:
    is_valid: bool
    decoded_text: str | None
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue]


def validate_file_metadata(
    filename: str,
    content_type: str | None,
) -> ValidationIssue | None:
    """Validate file extension and basic MIME type."""
    if not filename:
        return ValidationIssue(
            row_number=1,
            column="filename",
            value="",
            code="MISSING_FILENAME",
            severity="error",
            message="Upload filename is missing.",
        )

    ext = os.path.splitext(filename)[1].lower()
    if ext != ".csv":
        return ValidationIssue(
            row_number=1,
            column="filename",
            value=ext,
            code="INVALID_EXTENSION",
            severity="error",
            message=f"Invalid file extension '{ext}'. Only '.csv' files are accepted.",
        )

    # Check for executable or dangerous content types
    if content_type:
        ct_lower = content_type.lower()
        if any(bad in ct_lower for bad in ["executable", "msdownload", "application/x-sh", "application/x-bat"]):
            return ValidationIssue(
                row_number=1,
                column="content_type",
                value=content_type[:50],
                code="INVALID_CONTENT_TYPE",
                severity="error",
                message=f"Executable or dangerous MIME type '{content_type}' is rejected.",
            )

    return None


def validate_file_bytes(
    content_bytes: bytes,
    max_mb: float = 10.0,
) -> FileValidationResult:
    """Perform byte-level and text-decoding checks on uploaded file content."""
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    # 1. Empty check
    if not content_bytes or len(content_bytes.strip()) == 0:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="file",
                value="",
                code="EMPTY_FILE",
                severity="error",
                message="The uploaded CSV file is completely empty.",
            )
        )
        return FileValidationResult(False, None, errors, warnings)

    # 2. Size check
    max_bytes = int(max_mb * 1024 * 1024)
    if len(content_bytes) > max_bytes:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="file",
                value=f"{len(content_bytes)} bytes",
                code="FILE_OVERSIZED",
                severity="error",
                message=f"File size ({len(content_bytes) / (1024*1024):.2f} MB) exceeds maximum allowed limit of {max_mb:.0f} MB.",
            )
        )
        return FileValidationResult(False, None, errors, warnings)

    # 3. Encoding check (UTF-8 with BOM acceptance)
    decoded: str | None = None
    try:
        # utf-8-sig automatically strips the UTF-8 BOM if present
        decoded = content_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="file",
                value=f"byte offset {exc.start}",
                code="ENCODING_ERROR",
                severity="error",
                message="File is not valid UTF-8 text. Binary or non-UTF-8 encodings are rejected.",
            )
        )
        return FileValidationResult(False, None, errors, warnings)

    # 4. Header-only check (must have at least one data line)
    lines = [line.strip() for line in decoded.splitlines() if line.strip()]
    if len(lines) <= 1:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="file",
                value="",
                code="HEADER_ONLY_FILE",
                severity="error",
                message="The uploaded CSV contains a header but no data rows.",
            )
        )
        return FileValidationResult(False, None, errors, warnings)

    return FileValidationResult(True, decoded, errors, warnings)


def check_duplicate_headers(headers: list[str]) -> list[ValidationIssue]:
    """Check for duplicate column names in the CSV header."""
    errors: list[ValidationIssue] = []
    seen: set[str] = set()
    for h in headers:
        clean_h = h.strip()
        if clean_h in seen:
            errors.append(
                ValidationIssue(
                    row_number=1,
                    column=clean_h,
                    value=clean_h,
                    code="DUPLICATE_HEADER",
                    severity="error",
                    message=f"Duplicate column header '{clean_h}' detected in CSV header row.",
                )
            )
        seen.add(clean_h)
    return errors


def detect_secrets_in_headers(headers: list[str]) -> list[ValidationIssue]:
    """Detect headers that look like sensitive credentials or secrets."""
    errors: list[ValidationIssue] = []
    for h in headers:
        clean_h = h.strip()
        if SECRET_HEADER_PATTERN.search(clean_h):
            errors.append(
                ValidationIssue(
                    row_number=1,
                    column=clean_h,
                    value="[REDACTED_HEADER]",
                    code="SUSPECTED_SECRET_HEADER",
                    severity="error",
                    message=f"Column header '{clean_h}' appears to contain credentials or secret keys. Ingestion rejected for security.",
                )
            )
    return errors


def detect_secrets_in_records(
    records: list[dict[str, str]],
) -> list[ValidationIssue]:
    """Detect private key blocks or secrets in record values."""
    errors: list[ValidationIssue] = []
    for idx, row in enumerate(records, start=2):
        for col, val in row.items():
            if val and PRIVATE_KEY_BLOCK_PATTERN.search(str(val)):
                errors.append(
                    ValidationIssue(
                        row_number=idx,
                        column=col,
                        value="[PRIVATE_KEY_BLOCK_REDACTED]",
                        code="SECRET_CONTENT_DETECTED",
                        severity="error",
                        message=f"Row {idx} column '{col}' contains a private key block. Ingestion rejected for security.",
                    )
                )
    return errors


def check_forbidden_unit_columns(headers: list[str]) -> list[ValidationIssue]:
    """Reject columns implying other currencies (_usd) or non-annual frequencies."""
    errors: list[ValidationIssue] = []
    for h in headers:
        clean_h = h.strip()
        if FORBIDDEN_CURRENCY_PATTERN.search(clean_h):
            errors.append(
                ValidationIssue(
                    row_number=1,
                    column=clean_h,
                    value=clean_h,
                    code="FORBIDDEN_CURRENCY_UNIT",
                    severity="error",
                    message=f"Column '{clean_h}' implies a non-INR currency. Platform default currency is INR (₹). Use '_inr' or convert amounts.",
                )
            )
        if FORBIDDEN_FREQ_PATTERN.search(clean_h):
            errors.append(
                ValidationIssue(
                    row_number=1,
                    column=clean_h,
                    value=clean_h,
                    code="FORBIDDEN_FREQUENCY_UNIT",
                    severity="error",
                    message=f"Column '{clean_h}' implies a non-annual frequency. All frequencies must be annualized (events per year).",
                )
            )
    return errors
