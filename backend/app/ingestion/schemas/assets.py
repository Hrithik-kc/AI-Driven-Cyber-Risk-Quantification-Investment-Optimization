"""Declarative CSV schema for assets.csv (FR-03, Section 5.1).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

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

ALLOWED_ASSET_TYPES = [
    "server",
    "workstation",
    "database",
    "cloud_resource",
    "network_device",
    "application",
]

ALLOWED_CRITICALITIES = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "tier 1": "Critical",
    "tier 2": "High",
    "tier 3": "Medium",
    "tier 4": "Low",
    "tier 1 - mission critical": "Critical",
    "tier 2 - business critical": "High",
    "tier 3 - operational": "Medium",
    "tier 4 - non-critical": "Low",
}

DEFAULT_FRESHNESS_HOURS = 168.0  # 7 days


class AssetSchema:
    dataset_type = "assets"
    required_columns = [
        "asset_id",
        "asset_type",
        "criticality",
        "asset_value_inr",
        "internet_exposed",
        "source",
        "source_date",
    ]
    optional_columns = ["owner", "service_id"]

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

        # 1. asset_id
        val_id = normalize_whitespace(raw_row.get("asset_id", ""))
        if not val_id:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="asset_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="asset_id is required and cannot be empty.",
                )
            )
        else:
            cleaned["asset_id"] = val_id

        # 2. asset_type
        raw_type = normalize_whitespace(raw_row.get("asset_type", ""))
        norm_type, _ = normalize_controlled_value(raw_type, ALLOWED_ASSET_TYPES)
        if not norm_type:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="asset_type",
                    value=raw_type[:50],
                    code="INVALID_ASSET_TYPE",
                    severity="error",
                    message=f"asset_type '{raw_type}' is invalid. Allowed: {', '.join(ALLOWED_ASSET_TYPES)}.",
                )
            )
        else:
            cleaned["asset_type"] = norm_type

        # 3. criticality
        raw_crit = normalize_whitespace(raw_row.get("criticality", ""))
        mapped_crit = ALLOWED_CRITICALITIES.get(raw_crit.lower())
        if not mapped_crit:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="criticality",
                    value=raw_crit[:50],
                    code="INVALID_CRITICALITY",
                    severity="error",
                    message=f"criticality '{raw_crit}' is invalid. Allowed: Critical, High, Medium, Low.",
                )
            )
        else:
            cleaned["criticality"] = mapped_crit

        # 4. asset_value_inr
        raw_val = normalize_whitespace(raw_row.get("asset_value_inr", ""))
        try:
            val_num = float(raw_val)
            if math.isnan(val_num) or math.isinf(val_num) or val_num < 0:
                raise ValueError("Must be non-negative finite number")
            cleaned["asset_value_inr"] = round(val_num, 2)
        except Exception:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="asset_value_inr",
                    value=raw_val[:50],
                    code="INVALID_ASSET_VALUE",
                    severity="error",
                    message="asset_value_inr must be a valid non-negative number in INR.",
                )
            )

        # 5. internet_exposed
        raw_exp = normalize_whitespace(raw_row.get("internet_exposed", ""))
        try:
            cleaned["internet_exposed"] = normalize_boolean(raw_exp)
        except ValueError:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="internet_exposed",
                    value=raw_exp[:50],
                    code="INVALID_BOOLEAN",
                    severity="error",
                    message="internet_exposed must be a boolean (true/false, yes/no, 1/0).",
                )
            )

        # 6. owner & service_id (optional)
        cleaned["owner"] = normalize_whitespace(raw_row.get("owner", "")) or None
        svc_id = normalize_whitespace(raw_row.get("service_id", ""))
        if svc_id:
            cleaned["service_id"] = svc_id
            warnings.append(
                ValidationIssue(
                    row_number=row_number,
                    column="service_id",
                    value=svc_id[:50],
                    code="SERVICE_UNVERIFIED",
                    severity="warning",
                    message=f"service_id '{svc_id}' not verified (business_services.csv not yet imported).",
                )
            )
        else:
            cleaned["service_id"] = None

        # 7. source
        src = normalize_whitespace(raw_row.get("source", ""))
        cleaned["source"] = src or "default_source"

        # 8. source_date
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
                if dt > now_utc + timedelta(minutes=5):  # allow small clock skew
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
                    # Freshness check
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
