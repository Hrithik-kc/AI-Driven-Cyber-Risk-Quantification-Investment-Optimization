"""Base classes and issue models for declarative CSV schemas (FR-03).

Pure functions and dataclasses only. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Protocol


@dataclass
class ValidationIssue:
    row_number: int  # CSV line number (1-based, header = 1)
    column: str
    value: str  # Truncated, never echoes suspected secrets
    code: str
    severity: str  # "error" | "warning"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CSVSchema(Protocol):
    dataset_type: str
    required_columns: list[str]
    optional_columns: list[str]

    def validate_row(
        self,
        raw_row: dict[str, str],
        row_number: int,
    ) -> tuple[dict[str, Any], list[ValidationIssue], list[ValidationIssue]]:
        """Validate and parse a single row dictionary.

        Returns (cleaned_row_dict, errors, warnings).
        """
        ...

