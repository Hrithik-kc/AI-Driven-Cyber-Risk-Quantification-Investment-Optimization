"""Unit tests for Maturity Service (FR-26).

Tests CRUD, filtering, history retrieval, and enterprise summary calculation
against SQLite database session.
"""

import pytest
from backend.app.database import SessionLocal
from backend.app.services.maturity_service import (
    create_assessment,
    delete_assessment,
    get_assessment,
    get_control_maturity_history,
    get_maturity_summary,
    list_assessments,
    update_assessment,
)


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_maturity_service_crud_flow(db_session):
    """Full lifecycle: create, get, list, update, and delete."""
    # 1. Create
    data = {
        "assessment_id": "MAT-TEST-001",
        "control_id": "1",
        "maturity_level": 3,
        "assessor": "Auditor Alice",
        "notes": "Defined processes implemented across unit",
        "evidence_ref": "EVID-TEST-01",
    }
    created = create_assessment(db_session, data)
    assert created["assessment_id"] == "MAT-TEST-001"
    assert created["maturity_level"] == 3
    assert created["maturity_name"] == "Defined"

    # 2. Get by assessment_id
    fetched = get_assessment(db_session, "MAT-TEST-001")
    assert fetched["assessor"] == "Auditor Alice"
    assert fetched["control_id"] == "1"

    # 3. List
    assessments = list_assessments(db_session, control_id="1")
    assert any(a["assessment_id"] == "MAT-TEST-001" for a in assessments)

    # 4. Update
    updated = update_assessment(db_session, "MAT-TEST-001", {"maturity_level": 4, "notes": "Upgraded to Quantitatively Managed"})
    assert updated["maturity_level"] == 4
    assert updated["maturity_name"] == "Quantitatively Managed"
    assert "Upgraded" in updated["notes"]

    # 5. Delete
    deleted = delete_assessment(db_session, "MAT-TEST-001")
    assert deleted is True

    # 6. Verify 404 after deletion
    with pytest.raises(LookupError):
        get_assessment(db_session, "MAT-TEST-001")


def test_create_assessment_invalid_level(db_session):
    """Validation failure on invalid maturity level."""
    with pytest.raises(ValueError, match="Maturity level must be an integer between 1 and 5"):
        create_assessment(db_session, {
            "control_id": "1",
            "maturity_level": 7,
            "assessor": "Test",
        })


def test_get_control_maturity_history(db_session):
    """Retrieve history for a specific control with latest current assessment."""
    history = get_control_maturity_history(db_session, "1")
    assert history["control_id"] == "1"
    assert "history" in history
    assert "total_assessments" in history
    assert history["total_assessments"] >= 1
    assert "disclaimer" in history


def test_get_maturity_summary(db_session):
    """Enterprise maturity summary aggregation."""
    summary = get_maturity_summary(db_session)
    assert summary["total_assessed_controls"] >= 1
    assert "average_maturity" in summary
    assert "distribution" in summary
    assert 1 in summary["distribution"]
    assert 5 in summary["distribution"]
    assert summary["average_maturity"] >= 1.0

