"""
Routes for Remediation Recommendations (FR-28).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.services.recommendation_service import (
    generate_and_save_recommendations,
    list_recommendations,
    update_recommendation_status,
)

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


class GenerateRecommendationsRequest(BaseModel):
    budget: float | None = Field(None, ge=0.0, description="Optional security budget ceiling ($)")
    assessment_id: int | None = Field(None, description="Optional historical assessment ID")
    persist: bool = Field(True, description="Whether to persist generated recommendations into database")


class UpdateStatusRequest(BaseModel):
    status: str = Field(
        ...,
        description="Updated execution status: 'recommended', 'in_progress', 'completed', 'accepted_risk'",
    )


@router.post("/generate")
def generate_recommendations_endpoint(
    req: GenerateRecommendationsRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Generate prioritized, actionable remediation recommendations based on vulnerabilities, assets, and controls."""
    try:
        res = generate_and_save_recommendations(
            db=db,
            budget=req.budget,
            assessment_id=req.assessment_id,
            persist=req.persist,
            tenant_id=tenant_id,
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Recommendation generation failed: {str(e)}")


@router.get("")
@router.get("/")
def list_recommendations_endpoint(
    status: str | None = Query(None, description="Filter by execution status"),
    priority: str | None = Query(None, description="Filter by priority (Critical, High, Medium, Low)"),
    action_type: str | None = Query(None, description="Filter by action type"),
    asset_id: str | None = Query(None, description="Filter by target asset ID"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve stored remediation recommendations with optional filtering."""
    recs = list_recommendations(
        db=db,
        status=status,
        priority=priority,
        action_type=action_type,
        asset_id=asset_id,
        tenant_id=tenant_id,
    )
    return {"total": len(recs), "recommendations": recs}


@router.patch("/{recommendation_id}/status")
def update_recommendation_status_endpoint(
    recommendation_id: str = Path(..., description="Recommendation unique identifier"),
    req: UpdateStatusRequest = ...,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Update execution status for a remediation recommendation."""
    try:
        res = update_recommendation_status(
            db=db,
            recommendation_id=recommendation_id,
            new_status=req.status,
            tenant_id=tenant_id,
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update status: {str(e)}")
