"""Declarative CSV schema for incident_assumptions.csv (FR-03, Section 5.1).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

import math
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import normalize_whitespace


class IncidentAssumptionSchema:
    dataset_type = "incident_assumptions"
    required_columns = [
        "scenario_id",
        "event_frequency_per_year",
        "loss_magnitude_inr",
        "source_or_rationale",
    ]
    optional_columns = ["source", "source_date"]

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

        # 2. event_frequency_per_year
        raw_freq = normalize_whitespace(raw_row.get("event_frequency_per_year", ""))
        try:
            freq_num = float(raw_freq)
            if math.isnan(freq_num) or math.isinf(freq_num) or freq_num < 0:
                raise ValueError("Must be non-negative finite number")
            cleaned["event_frequency_per_year"] = round(freq_num, 4)

            # Warning if frequency > 365
            if freq_num > 365.0:
                warnings.append(
                    ValidationIssue(
                        row_number=row_number,
                        column="event_frequency_per_year",
                        value=raw_freq[:50],
                        code="HIGH_FREQUENCY_WARNING",
                        severity="warning",
                        message=f"event_frequency_per_year is {freq_num:,.1f} (> 365 events/year); verify if a per-day or per-hour unit was mistakenly supplied.",
                    )
                )
        except Exception:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="event_frequency_per_year",
                    value=raw_freq[:50],
                    code="INVALID_FREQUENCY",
                    severity="error",
                    message="event_frequency_per_year must be a non-negative annual rate.",
                )
            )

        # 3. loss_magnitude_inr
        raw_lm = normalize_whitespace(raw_row.get("loss_magnitude_inr", ""))
        try:
            lm_num = float(raw_lm)
            if math.isnan(lm_num) or math.isinf(lm_num) or lm_num < 0:
                raise ValueError("Must be non-negative finite number")
            cleaned["loss_magnitude_inr"] = round(lm_num, 2)
        except Exception:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="loss_magnitude_inr",
                    value=raw_lm[:50],
                    code="INVALID_LOSS_MAGNITUDE",
                    severity="error",
                    message="loss_magnitude_inr must be a valid non-negative number in INR.",
                )
            )

        # 4. source_or_rationale (strictly required, non-empty)
        raw_rat = normalize_whitespace(raw_row.get("source_or_rationale", ""))
        if not raw_rat:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="source_or_rationale",
                    value="",
                    code="MISSING_RATIONALE",
                    severity="error",
                    message="source_or_rationale is required (assumptions must document a rationale or source per PRD).",
                )
            )
        else:
            cleaned["source_or_rationale"] = raw_rat

        # Optional source & source_date
        cleaned["source"] = normalize_whitespace(raw_row.get("source", "")) or "assumptions"
        cleaned["source_date"] = None

        return cleaned, errors, warnings
