"""Declarative CSV schema for controls.csv (FR-03, Section 5.7).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

import math
from typing import Any

from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.normalizer import (
    normalize_whitespace,
    normalize_controlled_value,
)

ALLOWED_STATUSES = {
    "active": "active",
    "implemented": "active",
    "planned": "planned",
    "proposed": "planned",
    "retired": "retired",
    "disabled": "retired",
}


class ControlSchema:
    dataset_type = "controls"
    required_columns = [
        "control_id",
        "control_name",
        "cost_inr",
        "effectiveness_assumption",
    ]
    optional_columns = [
        "maturity_level",
        "status",
        "scope",
        "rationale",
        "dependencies",
    ]

    def validate_row(
        self,
        row: dict[str, Any],
        row_number: int,
        ref_context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, list[ValidationIssue]]:
        issues: list[ValidationIssue] = []

        # 1. control_id
        raw_cid = row.get("control_id")
        if raw_cid is None or str(raw_cid).strip() == "" or str(raw_cid).lower() == "nan":
            issues.append(
                ValidationIssue(
                    row_number=row_number,
                    column="control_id",
                    value=raw_cid,
                    code="REQUIRED_FIELD_EMPTY",
                    severity="error",
                    message="control_id is required and cannot be empty.",
                )
            )
            return None, issues
        control_id = normalize_whitespace(str(raw_cid))

        # 2. control_name
        raw_name = row.get("control_name")
        if raw_name is None or str(raw_name).strip() == "" or str(raw_name).lower() == "nan":
            issues.append(
                ValidationIssue(
                    row_number=row_number,
                    column="control_name",
                    value=raw_name,
                    code="REQUIRED_FIELD_EMPTY",
                    severity="error",
                    message="control_name is required.",
                )
            )
            return None, issues
        control_name = normalize_whitespace(str(raw_name))

        # 3. cost_inr
        raw_cost = row.get("cost_inr")
        try:
            cost_inr = float(raw_cost)
            if math.isnan(cost_inr) or cost_inr < 0:
                raise ValueError()
        except Exception:
            issues.append(
                ValidationIssue(
                    row_number=row_number,
                    column="cost_inr",
                    value=raw_cost,
                    code="INVALID_COST",
                    severity="error",
                    message=f"cost_inr must be a non-negative float. Received: {raw_cost}",
                )
            )
            return None, issues

        # 4. effectiveness_assumption
        raw_eff = row.get("effectiveness_assumption")
        try:
            eff = float(raw_eff)
            if math.isnan(eff) or eff < 0.0 or eff > 1.0:
                raise ValueError()
        except Exception:
            issues.append(
                ValidationIssue(
                    row_number=row_number,
                    column="effectiveness_assumption",
                    value=raw_eff,
                    code="INVALID_EFFECTIVENESS",
                    severity="error",
                    message=f"effectiveness_assumption must be between 0.0 and 1.0. Received: {raw_eff}",
                )
            )
            return None, issues

        # 5. Optional maturity_level
        maturity_level = 1
        raw_mat = row.get("maturity_level")
        if raw_mat is not None and str(raw_mat).strip() not in ("", "nan"):
            try:
                mat_int = int(float(raw_mat))
                if 1 <= mat_int <= 5:
                    maturity_level = mat_int
                else:
                    issues.append(
                        ValidationIssue(
                            row_number=row_number,
                            column="maturity_level",
                            value=raw_mat,
                            code="INVALID_MATURITY",
                            severity="error",
                            message="maturity_level must be an integer between 1 and 5.",
                        )
                    )
                    return None, issues
            except Exception:
                issues.append(
                    ValidationIssue(
                        row_number=row_number,
                        column="maturity_level",
                        value=raw_mat,
                        code="INVALID_MATURITY",
                        severity="error",
                        message=f"maturity_level must be an integer. Received: {raw_mat}",
                    )
                )
                return None, issues

        # 6. Optional status
        status = "active"
        raw_status = row.get("status")
        if raw_status is not None and str(raw_status).strip() not in ("", "nan"):
            canonical, _ = normalize_controlled_value(str(raw_status), list(ALLOWED_STATUSES.keys()))
            status = ALLOWED_STATUSES.get(canonical, "active") if canonical else "active"

        # 7. Optional fields
        scope = normalize_whitespace(str(row.get("scope", ""))) if row.get("scope") is not None and str(row.get("scope")).lower() != "nan" else None
        rationale = normalize_whitespace(str(row.get("rationale", ""))) if row.get("rationale") is not None and str(row.get("rationale")).lower() != "nan" else None
        dependencies = normalize_whitespace(str(row.get("dependencies", ""))) if row.get("dependencies") is not None and str(row.get("dependencies")).lower() != "nan" else None

        cleaned = {
            "control_id": control_id,
            "control_name": control_name,
            "cost_inr": cost_inr,
            "effectiveness_assumption": eff,
            "maturity_level": maturity_level,
            "status": status,
            "scope": scope,
            "rationale": rationale,
            "dependencies": dependencies,
        }
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        return cleaned, errors, warnings
