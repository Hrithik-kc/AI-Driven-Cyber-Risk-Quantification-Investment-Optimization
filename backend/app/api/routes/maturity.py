"""Routes for Control Maturity Assessments (FR-26).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.maturity_service import (
    create_assessment,
    get_assessment,
    list_assessments,
    update_assessment,
    delete_assessment,
    get_control_maturity_history,
    get_maturity_summary,
)

router = APIRouter(prefix="/api/maturity", tags=["maturity"])


class MaturityCreateRequest(BaseModel):
    control_id: str = Field(..., description="Target control ID or name")
    maturity_level: int = Field(..., ge=1, le=5, description="Maturity level (1-5 CMMI/NIST scale)")
    assessor: str = Field("Internal Assessor", description="Assessor name or department")
    assessment_date: str | None = Field(None, description="ISO assessment timestamp")
    notes: str | None = Field(None, description="Assessment context and observations")
    evidence_ref: str | None = Field(None, description="Audit or implementation evidence identifier")
    assessment_id: str | None = Field(None, description="Optional custom unique assessment ID")


class MaturityUpdateRequest(BaseModel):
    maturity_level: int | None = Field(None, ge=1, le=5, description="Updated maturity level (1-5)")
    assessor: str | None = Field(None, description="Updated assessor name")
    assessment_date: str | None = Field(None, description="Updated ISO timestamp")
    notes: str | None = Field(None, description="Updated notes")
    evidence_ref: str | None = Field(None, description="Updated evidence reference")


@router.post("/assessments")
def create_assessment_endpoint(
    req: MaturityCreateRequest,
    db: Session = Depends(get_db),
):
    """Create a new control maturity assessment record."""
    try:
        return create_assessment(db=db, data=req.model_dump())
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to record maturity assessment: {str(e)}")


@router.get("/assessments")
def list_assessments_endpoint(
    control_id: str | None = Query(None, description="Filter by control ID"),
    min_level: int | None = Query(None, ge=1, le=5, description="Filter by minimum maturity level"),
    max_level: int | None = Query(None, ge=1, le=5, description="Filter by maximum maturity level"),
    db: Session = Depends(get_db),
):
    """Retrieve all control maturity assessment records matching filters."""
    items = list_assessments(db=db, control_id=control_id, min_level=min_level, max_level=max_level)
    return {"assessments": items, "total": len(items)}


@router.get("/summary")
@router.get("/portfolio")
def get_maturity_summary_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve organizational control maturity summary, distribution, and gap metrics."""
    return get_maturity_summary(db=db)


@router.get("/controls/{control_id}")
def get_control_history_endpoint(
    control_id: str = Path(..., description="Control ID"),
    db: Session = Depends(get_db),
):
    """Retrieve current maturity status and longitudinal assessment history for a control."""
    return get_control_maturity_history(db=db, control_id=control_id)


@router.get("/assessments/{id}")
def get_assessment_endpoint(
    id: str = Path(..., description="Assessment ID or primary key"),
    db: Session = Depends(get_db),
):
    """Retrieve a single maturity assessment by ID."""
    try:
        return get_assessment(db=db, assessment_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.put("/assessments/{id}")
def update_assessment_endpoint(
    req: MaturityUpdateRequest,
    id: str = Path(..., description="Assessment ID or primary key"),
    db: Session = Depends(get_db),
):
    """Update fields on an existing control maturity assessment."""
    try:
        return update_assessment(db=db, assessment_id=id, data=req.model_dump(exclude_unset=True))
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.delete("/assessments/{id}")
def delete_assessment_endpoint(
    id: str = Path(..., description="Assessment ID or primary key"),
    db: Session = Depends(get_db),
):
    """Delete a control maturity assessment."""
    try:
        delete_assessment(db=db, assessment_id=id)
        return {"status": "deleted", "assessment_id": id}
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
