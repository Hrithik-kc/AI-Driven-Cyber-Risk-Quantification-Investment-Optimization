"""Control Maturity Service (FR-26).

Orchestrates database persistence for maturity assessments and links with
the pure maturity engine in backend/app/engine/maturity.py.
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import ControlMaturityRecord, Control
from backend.app.engine.maturity import (
    validate_maturity_level,
    compute_maturity_profile,
    MATURITY_SCALE,
    MATURITY_DISCLAIMER,
)


def _serialize_record(rec: ControlMaturityRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "assessment_id": rec.assessment_id,
        "control_id": rec.control_id,
        "maturity_level": rec.maturity_level,
        "maturity_name": MATURITY_SCALE.get(rec.maturity_level, {}).get("name", "Unknown"),
        "assessor": rec.assessor,
        "assessment_date": rec.assessment_date.isoformat() if rec.assessment_date else None,
        "notes": rec.notes,
        "evidence_ref": rec.evidence_ref,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def create_assessment(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Create and persist a new control maturity assessment."""
    level = validate_maturity_level(data["maturity_level"])
    control_id = str(data["control_id"]).strip()
    if not control_id:
        raise ValueError("control_id is required.")

    # Check if control exists
    control = db.query(Control).filter(
        (Control.id == control_id) | (Control.name == control_id)
    ).first()

    assessment_id = data.get("assessment_id") or f"MAT-{uuid.uuid4().hex[:8].upper()}"

    # Check for existing assessment_id conflict
    existing = db.query(ControlMaturityRecord).filter(
        ControlMaturityRecord.assessment_id == assessment_id
    ).first()
    if existing:
        raise ValueError(f"Assessment with ID '{assessment_id}' already exists.")

    ass_date = data.get("assessment_date")
    if isinstance(ass_date, str):
        ass_date = datetime.fromisoformat(ass_date)
    elif not ass_date:
        ass_date = datetime.now(timezone.utc)

    rec = ControlMaturityRecord(
        assessment_id=assessment_id,
        control_id=control_id,
        maturity_level=level,
        assessor=data.get("assessor", "Internal Assessor"),
        assessment_date=ass_date,
        notes=data.get("notes"),
        evidence_ref=data.get("evidence_ref"),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    res = _serialize_record(rec)
    res["control_name"] = control.name if control else None
    return res


def get_assessment(db: Session, assessment_id: str) -> dict[str, Any]:
    """Retrieve a single maturity assessment by assessment_id or integer ID."""
    rec = None
    if assessment_id.isdigit():
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.id == int(assessment_id)).first()
    if not rec:
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.assessment_id == assessment_id).first()

    if not rec:
        raise LookupError(f"Maturity assessment '{assessment_id}' not found.")
    return _serialize_record(rec)


def list_assessments(
    db: Session,
    control_id: str | None = None,
    min_level: int | None = None,
    max_level: int | None = None,
) -> list[dict[str, Any]]:
    """List maturity assessments with optional filters."""
    query = db.query(ControlMaturityRecord)
    if control_id:
        query = query.filter(ControlMaturityRecord.control_id == control_id)
    if min_level is not None:
        query = query.filter(ControlMaturityRecord.maturity_level >= min_level)
    if max_level is not None:
        query = query.filter(ControlMaturityRecord.maturity_level <= max_level)

    records = query.order_by(ControlMaturityRecord.assessment_date.desc()).all()
    return [_serialize_record(r) for r in records]


def update_assessment(db: Session, assessment_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Update an existing maturity assessment."""
    rec = None
    if assessment_id.isdigit():
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.id == int(assessment_id)).first()
    if not rec:
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.assessment_id == assessment_id).first()

    if not rec:
        raise LookupError(f"Maturity assessment '{assessment_id}' not found.")

    if "maturity_level" in data:
        rec.maturity_level = validate_maturity_level(data["maturity_level"])
    if "assessor" in data:
        rec.assessor = str(data["assessor"])
    if "notes" in data:
        rec.notes = data["notes"]
    if "evidence_ref" in data:
        rec.evidence_ref = data["evidence_ref"]
    if "assessment_date" in data:
        ass_date = data["assessment_date"]
        if isinstance(ass_date, str):
            ass_date = datetime.fromisoformat(ass_date)
        rec.assessment_date = ass_date

    rec.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def delete_assessment(db: Session, assessment_id: str) -> bool:
    """Delete a maturity assessment by ID."""
    rec = None
    if assessment_id.isdigit():
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.id == int(assessment_id)).first()
    if not rec:
        rec = db.query(ControlMaturityRecord).filter(ControlMaturityRecord.assessment_id == assessment_id).first()

    if not rec:
        raise LookupError(f"Maturity assessment '{assessment_id}' not found.")

    db.delete(rec)
    db.commit()
    return True


def get_control_maturity_history(db: Session, control_id: str) -> dict[str, Any]:
    """Retrieve full history of maturity assessments for a specific control."""
    records = db.query(ControlMaturityRecord).filter(
        ControlMaturityRecord.control_id == control_id
    ).order_by(ControlMaturityRecord.assessment_date.desc()).all()

    control = db.query(Control).filter(
        (Control.id == control_id) | (Control.name == control_id)
    ).first()

    items = [_serialize_record(r) for r in records]
    current = items[0] if items else None

    return {
        "control_id": control_id,
        "control_name": control.name if control else None,
        "current_maturity": current,
        "history": items,
        "total_assessments": len(items),
        "disclaimer": MATURITY_DISCLAIMER,
    }


def get_maturity_summary(db: Session) -> dict[str, Any]:
    """Compute enterprise-wide maturity summary across all controls."""
    # Query latest assessment for each control
    all_recs = db.query(ControlMaturityRecord).order_by(
        ControlMaturityRecord.assessment_date.asc()
    ).all()

    # Get latest per control_id
    latest_by_control: dict[str, dict[str, Any]] = {}
    for r in all_recs:
        latest_by_control[r.control_id] = {
            "control_id": r.control_id,
            "maturity_level": r.maturity_level,
        }

    total_controls = db.query(Control).count()
    profile = compute_maturity_profile(
        assessments=list(latest_by_control.values()),
        total_controls_count=total_controls,
    )
    return profile
