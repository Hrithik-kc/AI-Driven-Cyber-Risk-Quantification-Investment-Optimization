"""Declarative CSV schema for downtime_assumptions.csv (FR-25, Section 5.6).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

import math
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import (
    normalize_whitespace,
    normalize_iso_date,
    normalize_boolean,
)


class DowntimeAssumptionSchema:
    dataset_type = "downtime_assumptions"
    required_columns = [
        "scenario_id",
        "outage_duration_hours",
        "downtime_cost_per_hour_inr",
    ]
    optional_columns = [
        "service_id",
        "asset_id",
        "included_cost_categories",
        "already_in_loss_magnitude",
        "direct_loss_inr",
        "source",
        "source_date",
    ]

    def validate_row(
        self,
        raw_row: dict[str, str],
        row_number: int,
    ) -> tuple[dict[str, Any], list[ValidationIssue], list[ValidationIssue]]:
        errors: list[ValidationIssue] = []
        warnings: list[ValidationIssue] = []
        cleaned: dict[str, Any] = {}

        # 1. scenario_id
        val_id = normalize_whitespace(raw_row.get("scenario_id", ""))
        if not val_id:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="scenario_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="scenario_id is required.",
                )
            )
        else:
            cleaned["scenario_id"] = val_id

        # 2. service_id / asset_id
        cleaned["service_id"] = normalize_whitespace(raw_row.get("service_id", "")) or None
        cleaned["asset_id"] = normalize_whitespace(raw_row.get("asset_id", "")) or None

        # 3. outage_duration_hours
        hours_raw = raw_row.get("outage_duration_hours", "")
        try:
            hours_val = float(hours_raw)
            if math.isnan(hours_val) or math.isinf(hours_val) or hours_val < 0.0:
                raise ValueError()
            cleaned["outage_duration_hours"] = hours_val
        except (ValueError, TypeError):
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="outage_duration_hours",
                    value=hours_raw,
                    code="INVALID_DURATION",
                    severity="error",
                    message=f"outage_duration_hours must be a non-negative number, got '{hours_raw}'.",
                )
            )

        # 4. downtime_cost_per_hour_inr
        cost_raw = raw_row.get("downtime_cost_per_hour_inr", "")
        try:
            cost_val = float(cost_raw)
            if math.isnan(cost_val) or math.isinf(cost_val) or cost_val < 0.0:
                raise ValueError()
            cleaned["downtime_cost_per_hour_inr"] = cost_val
        except (ValueError, TypeError):
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="downtime_cost_per_hour_inr",
                    value=cost_raw,
                    code="INVALID_HOURLY_COST",
                    severity="error",
                    message=f"downtime_cost_per_hour_inr must be a non-negative number, got '{cost_raw}'.",
                )
            )

        # 5. included_cost_categories
        cleaned["included_cost_categories"] = normalize_whitespace(raw_row.get("included_cost_categories", "")) or None

        # 6. already_in_loss_magnitude
        sub_raw = raw_row.get("already_in_loss_magnitude", "false")
        norm_sub, sub_err = normalize_boolean(sub_raw)
        if sub_err:
            cleaned["already_in_loss_magnitude"] = False
        else:
            cleaned["already_in_loss_magnitude"] = norm_sub

        # 7. direct_loss_inr
        direct_raw = raw_row.get("direct_loss_inr", "0")
        try:
            direct_val = float(direct_raw) if direct_raw else 0.0
            if direct_val < 0.0 or math.isnan(direct_val) or math.isinf(direct_val):
                raise ValueError()
            cleaned["direct_loss_inr"] = direct_val
        except (ValueError, TypeError):
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="direct_loss_inr",
                    value=direct_raw,
                    code="INVALID_DIRECT_LOSS",
                    severity="error",
                    message=f"direct_loss_inr must be a non-negative number, got '{direct_raw}'.",
                )
            )

        # 8. source & source_date
        cleaned["source"] = normalize_whitespace(raw_row.get("source", "BusinessImpactAnalysis")) or "BusinessImpactAnalysis"
        s_date_raw = raw_row.get("source_date", "")
        norm_date, _ = normalize_iso_date(s_date_raw)
        cleaned["source_date"] = norm_date

        return cleaned, errors, warnings
