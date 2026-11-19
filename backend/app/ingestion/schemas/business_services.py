"""Declarative CSV schema for business_services.csv (FR-25, Section 5.6).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import (
    normalize_whitespace,
    normalize_iso_date,
    normalize_controlled_value,
)

ALLOWED_CRITICALITIES = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "tier 1": "Critical",
    "tier 2": "High",
    "tier 3": "Medium",
    "tier 4": "Low",
}


class BusinessServiceSchema:
    dataset_type = "business_services"
    required_columns = ["service_id", "name", "criticality"]
    optional_columns = ["owner", "dependencies", "source", "source_date"]

    def validate_row(
        self,
        raw_row: dict[str, str],
        row_number: int,
    ) -> tuple[dict[str, Any], list[ValidationIssue], list[ValidationIssue]]:
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []
        cleaned: dict[str, Any] = {}

        # 1. service_id
        val_id = normalize_whitespace(raw_row.get("service_id", ""))
        if not val_id:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="service_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="service_id is required.",
                )
            )
        else:
            cleaned["service_id"] = val_id

        # 2. name
        name = normalize_whitespace(raw_row.get("name", ""))
        if not name:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="name",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="name is required.",
                )
            )
        else:
            cleaned["name"] = name

        # 3. criticality
        crit_raw = raw_row.get("criticality", "")
        norm_crit = normalize_controlled_value(crit_raw, ALLOWED_CRITICALITIES)
        if norm_crit is None:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="criticality",
                    value=crit_raw,
                    code="INVALID_CRITICALITY",
                    severity="error",
                    message=f"Criticality '{crit_raw}' is not valid. Expected Critical, High, Medium, or Low.",
                )
            )
        else:
            cleaned["criticality"] = norm_crit

        # 4. owner
        cleaned["owner"] = normalize_whitespace(raw_row.get("owner", "")) or None

        # 5. dependencies
        cleaned["dependencies"] = normalize_whitespace(raw_row.get("dependencies", "")) or None

        # 6. source
        cleaned["source"] = normalize_whitespace(raw_row.get("source", "ServiceCatalog")) or "ServiceCatalog"

        # 7. source_date
        s_date_raw = raw_row.get("source_date", "")
        norm_date, date_err = normalize_iso_date(s_date_raw)
        if date_err:
            from datetime import datetime, timezone
            cleaned["source_date"] = datetime.now(timezone.utc)
        else:
            cleaned["source_date"] = norm_date

        return cleaned, errors, warnings
