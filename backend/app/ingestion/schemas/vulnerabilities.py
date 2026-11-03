"""Declarative CSV schema for vulnerabilities.csv (FR-03, Section 5.1).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

import re
import math
from datetime import datetime, timezone, timedelta
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import (
    normalize_boolean,
    normalize_whitespace,
    normalize_iso_date,
    normalize_controlled_value,
)

CVE_PATTERN = re.compile(r"^CVE-\d{4}-\d{4,}$", re.IGNORECASE)

ALLOWED_VULN_STATUSES = [
    "open",
    "in_progress",
    "mitigated",
    "resolved",
    "accepted",
]

DEFAULT_FRESHNESS_HOURS = 168.0


class VulnerabilitySchema:
    dataset_type = "vulnerabilities"
    required_columns = [
        "cve_id",
        "asset_id",
        "known_exploited",
        "status",
        "source",
        "source_date",
    ]
    optional_columns = ["cvss_score"]

    def __init__(self, freshness_hours: float = DEFAULT_FRESHNESS_HOURS):
        self.freshness_hours = freshness_hours

    def validate_row(
        self,
        raw_row: dict[str, str],
        row_number: int,
    ) -> tuple[dict[str, Any], list[ValidationIssue], list[ValidationIssue]]:
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []
        cleaned: dict[str, Any] = {}

        # 1. cve_id
        raw_cve = normalize_whitespace(raw_row.get("cve_id", "")).upper()
        if not raw_cve:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="cve_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="cve_id is required.",
                )
            )
        elif not CVE_PATTERN.match(raw_cve):
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="cve_id",
                    value=raw_cve[:50],
                    code="INVALID_CVE_PATTERN",
                    severity="error",
                    message="cve_id must match standard CVE format (e.g. CVE-2024-21413).",
                )
            )
        else:
            cleaned["cve_id"] = raw_cve

        # 2. asset_id
        raw_asset = normalize_whitespace(raw_row.get("asset_id", ""))
        if not raw_asset:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="asset_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="asset_id is required.",
                )
            )
        else:
            cleaned["asset_id"] = raw_asset

        # 3. cvss_score (optional, but 0.0-10.0 if provided)
        raw_cvss = normalize_whitespace(raw_row.get("cvss_score", ""))
        if raw_cvss:
            try:
                cvss_num = float(raw_cvss)
                if math.isnan(cvss_num) or math.isinf(cvss_num) or not (0.0 <= cvss_num <= 10.0):
                    raise ValueError("Out of range")
                cleaned["cvss_score"] = round(cvss_num, 1)
            except Exception:
                errors.append(
                    ValidationIssue(
                        row_number=row_number,
                        column="cvss_score",
                        value=raw_cvss[:50],
                        code="CVSS_OUT_OF_RANGE",
                        severity="error",
                        message="cvss_score must be a number between 0.0 and 10.0.",
                    )
                )
        else:
            cleaned["cvss_score"] = None

        # 4. known_exploited
        raw_kev = normalize_whitespace(raw_row.get("known_exploited", ""))
        try:
            cleaned["known_exploited"] = normalize_boolean(raw_kev)
        except ValueError:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="known_exploited",
                    value=raw_kev[:50],
                    code="INVALID_BOOLEAN",
                    severity="error",
                    message="known_exploited must be a boolean (true/false, yes/no, 1/0).",
                )
            )

        # 5. status
        raw_status = normalize_whitespace(raw_row.get("status", ""))
        norm_status, _ = normalize_controlled_value(raw_status, ALLOWED_VULN_STATUSES)
        if not norm_status:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="status",
                    value=raw_status[:50],
                    code="INVALID_STATUS",
                    severity="error",
                    message=f"status '{raw_status}' is invalid. Allowed: {', '.join(ALLOWED_VULN_STATUSES)}.",
                )
            )
        else:
            cleaned["status"] = norm_status

        # 6. source
        src = normalize_whitespace(raw_row.get("source", ""))
        cleaned["source"] = src or "default_scanner"

        # 7. source_date
        raw_date = normalize_whitespace(raw_row.get("source_date", ""))
        if not raw_date:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="source_date",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="source_date is required (ISO 8601).",
                )
            )
        else:
            try:
                dt = normalize_iso_date(raw_date)
                now_utc = datetime.now(timezone.utc)
                if dt > now_utc + timedelta(minutes=5):
                    errors.append(
                        ValidationIssue(
                            row_number=row_number,
                            column="source_date",
                            value=raw_date[:50],
                            code="FUTURE_DATE",
                            severity="error",
                            message="source_date cannot be in the future.",
                        )
                    )
                else:
                    cleaned["source_date"] = dt
                    age_hours = (now_utc - dt).total_seconds() / 3600.0
                    if age_hours > self.freshness_hours:
                        warnings.append(
                            ValidationIssue(
                                row_number=row_number,
                                column="source_date",
                                value=raw_date[:50],
                                code="STALE_DATA",
                                severity="warning",
                                message=f"source_date is {int(age_hours / 24)} days old (exceeds freshness threshold of {int(self.freshness_hours)} hours).",
                            )
                        )
            except Exception:
                errors.append(
                    ValidationIssue(
                        row_number=row_number,
                        column="source_date",
                        value=raw_date[:50],
                        code="INVALID_DATE_FORMAT",
                        severity="error",
                        message="source_date must be a valid ISO 8601 date or datetime.",
                    )
                )

        return cleaned, errors, warnings
