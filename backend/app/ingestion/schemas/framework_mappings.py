"""Declarative CSV schema for framework_mappings.csv (FR-31, Section 5.11).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import (
    normalize_whitespace,
    normalize_iso_date,
)
from backend.app.engine.governance.mapper import (
    validate_framework_identifier,
    VALID_REVIEW_STATUSES,
    VALID_IMPLEMENTATION_STATUSES,
)


class FrameworkMappingSchema:
    dataset_type = "framework_mappings"
    required_columns = [
        "mapping_id",
        "framework_control_or_outcome",
        "control_id",
    ]
    optional_columns = [
        "framework_id",
        "function_id",
        "category_id",
        "subcategory_id",
        "evidence_ref",
        "mapping_rationale",
        "review_status",
        "implementation_status",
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

        # 1. mapping_id
        val_id = normalize_whitespace(raw_row.get("mapping_id", ""))
        if not val_id:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="mapping_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="mapping_id is required.",
                )
            )
        else:
            cleaned["mapping_id"] = val_id

        # 2. framework_control_or_outcome
        outcome_raw = normalize_whitespace(raw_row.get("framework_control_or_outcome", ""))
        if not outcome_raw:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="framework_control_or_outcome",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="framework_control_or_outcome is required.",
                )
            )
        else:
            is_valid, func_id, cat_id, sub_id = validate_framework_identifier(outcome_raw)
            if not is_valid:
                errors.append(
                    ValidationIssue(
                        row_number=row_number,
                        column="framework_control_or_outcome",
                        value=outcome_raw,
                        code="INVALID_FRAMEWORK_IDENTIFIER",
                        severity="error",
                        message=f"'{outcome_raw}' is not a recognized NIST CSF 2.0 Function, Category, or Subcategory identifier.",
                    )
                )
            else:
                cleaned["framework_control_or_outcome"] = outcome_raw
                cleaned["function_id"] = func_id or normalize_whitespace(raw_row.get("function_id", ""))
                cleaned["category_id"] = cat_id or normalize_whitespace(raw_row.get("category_id", ""))
                cleaned["subcategory_id"] = sub_id or normalize_whitespace(raw_row.get("subcategory_id", ""))

        # 3. control_id
        ctrl_id = normalize_whitespace(raw_row.get("control_id", ""))
        if not ctrl_id:
            errors.append(
                ValidationIssue(
                    row_number=row_number,
                    column="control_id",
                    value="",
                    code="MISSING_REQUIRED_FIELD",
                    severity="error",
                    message="control_id is required.",
                )
            )
        else:
            cleaned["control_id"] = ctrl_id

        # 4. framework_id
        cleaned["framework_id"] = normalize_whitespace(raw_row.get("framework_id", "NIST_CSF_2_0")) or "NIST_CSF_2_0"

        # 5. evidence_ref
        ev_ref = normalize_whitespace(raw_row.get("evidence_ref", ""))
        cleaned["evidence_ref"] = ev_ref or None

        # 6. mapping_rationale
        rationale = normalize_whitespace(raw_row.get("mapping_rationale", ""))
        cleaned["mapping_rationale"] = rationale or f"Mapped {ctrl_id} to {outcome_raw}"

        # 7. review_status
        rev_raw = normalize_whitespace(raw_row.get("review_status", "review_required")).lower()
        if rev_raw not in VALID_REVIEW_STATUSES:
            rev_raw = "review_required"
        if rev_raw == "mapped" and not ev_ref:
            rev_raw = "evidence_missing"
        cleaned["review_status"] = rev_raw

        # 8. implementation_status
        imp_raw = normalize_whitespace(raw_row.get("implementation_status", "planned")).lower()
        if imp_raw not in VALID_IMPLEMENTATION_STATUSES:
            imp_raw = "planned"
        cleaned["implementation_status"] = imp_raw

        # 9. source & source_date
        cleaned["source"] = normalize_whitespace(raw_row.get("source", "GovernanceAudit")) or "GovernanceAudit"
        s_date_raw = raw_row.get("source_date", "")
        norm_date, _ = normalize_iso_date(s_date_raw)
        cleaned["source_date"] = norm_date

        return cleaned, errors, warnings
