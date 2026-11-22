"""Unit tests for ControlSchema (Data Ingestion & Provenance).

Tests schema validation for controls.csv: mandatory columns, valid data types,
cost bounds, effectiveness [0.0, 1.0], and optional maturity level.
"""

import pytest
from backend.app.ingestion.schemas.controls import ControlSchema


@pytest.fixture
def schema():
    return ControlSchema()


def test_validate_valid_control_row(schema):
    """Valid control row passes without errors."""
    row = {
        "control_id": "CTRL-901",
        "control_name": "Zero Trust Network Access",
        "cost_inr": "500000",
        "effectiveness_assumption": "0.35",
        "maturity_level": "3",
        "status": "active",
    }
    res = schema.validate_row(row, row_number=2)
    normalized, issues = res[0], res[1]
    assert len(issues) == 0
    assert normalized is not None
    assert normalized["control_id"] == "CTRL-901"
    assert normalized["cost_inr"] == 500000.0
    assert normalized["effectiveness_assumption"] == 0.35
    assert normalized["maturity_level"] == 3
    assert normalized["status"] == "active"


def test_validate_missing_control_id(schema):
    """Missing control_id generates error."""
    row = {
        "control_name": "Zero Trust Network Access",
        "cost_inr": "500000",
        "effectiveness_assumption": "0.35",
    }
    res = schema.validate_row(row, row_number=2)
    normalized, issues = res[0], res[1]
    assert normalized is None
    assert any(i.code == "REQUIRED_FIELD_EMPTY" and i.column == "control_id" for i in issues)


def test_validate_negative_cost(schema):
    """Negative cost generates INVALID_COST error."""
    row = {
        "control_id": "CTRL-902",
        "control_name": "Invalid Cost Control",
        "cost_inr": "-1000",
        "effectiveness_assumption": "0.20",
    }
    res = schema.validate_row(row, row_number=2)
    normalized, issues = res[0], res[1]
    assert normalized is None
    assert any(i.code == "INVALID_COST" for i in issues)


def test_validate_invalid_effectiveness(schema):
    """Effectiveness > 1.0 or < 0.0 generates INVALID_EFFECTIVENESS error."""
    row = {
        "control_id": "CTRL-903",
        "control_name": "Over-effective Control",
        "cost_inr": "10000",
        "effectiveness_assumption": "1.50",
    }
    res = schema.validate_row(row, row_number=2)
    normalized, issues = res[0], res[1]
    assert normalized is None
    assert any(i.code == "INVALID_EFFECTIVENESS" for i in issues)


def test_validate_invalid_maturity_level(schema):
    """Maturity level outside 1-5 generates INVALID_MATURITY error."""
    row = {
        "control_id": "CTRL-904",
        "control_name": "Invalid Maturity Control",
        "cost_inr": "10000",
        "effectiveness_assumption": "0.25",
        "maturity_level": "9",
    }
    res = schema.validate_row(row, row_number=2)
    normalized, issues = res[0], res[1]
    assert normalized is None
    assert any(i.code == "INVALID_MATURITY" for i in issues)

