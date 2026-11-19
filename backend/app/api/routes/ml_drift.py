"""API routes for ML Model Drift Monitoring (FR-24).

Exposes endpoints for evaluating feature and prediction drift, viewing drift status,
and auditing drift history per PRD Section 5.2 and Section 7.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.ml_drift_service import (
    evaluate_drift,
    get_latest_drift_status,
    list_drift_history,
    get_drift_summary,
)

router = APIRouter(prefix="/api/ml/drift", tags=["ml-drift"])


class DriftEvaluateRequest(BaseModel):
    features_data: list[dict[str, Any]] | None = Field(
        None,
        description="Optional batch of feature observations ({cvss_score, is_kev, age_in_days}). Defaults to live/simulated distribution.",
    )
    observed_labels: list[float] | None = Field(
        None,
        description="Optional ground truth observed Loss Event Frequencies for degradation analysis",
    )
    notes: str | None = Field(None, description="Optional evaluation context or trigger reason")


@router.post(
    "/evaluate",
    status_code=status.HTTP_201_CREATED,
    summary="Trigger ML model drift evaluation (FR-24)",
    description="Calculate Population Stability Index (PSI), Kolmogorov-Smirnov test, and prediction shift vs. baseline.",
)
def evaluate_drift_endpoint(
    req: DriftEvaluateRequest = DriftEvaluateRequest(),
    db: Session = Depends(get_db),
):
    return evaluate_drift(
        db=db,
        features_data=req.features_data,
        observed_labels=req.observed_labels,
        notes=req.notes,
    )


@router.get(
    "/status",
    summary="Get current ML model drift status (FR-24)",
    description="Retrieve latest drift evaluation metrics, status (stable, warning, critical), and recommendation.",
)
def get_drift_status_endpoint(
    db: Session = Depends(get_db),
):
    return get_latest_drift_status(db=db)


@router.get(
    "/history",
    summary="List ML model drift evaluation history (FR-24)",
    description="Retrieve historical evaluation runs for auditability and drift trend analysis.",
)
def list_drift_history_endpoint(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    items = list_drift_history(db=db, limit=limit, offset=offset)
    return {"history": items, "count": len(items), "limit": limit, "offset": offset}


@router.get(
    "/summary",
    summary="Get ML model drift summary metrics (FR-24)",
    description="Aggregate status distribution and recommendation across evaluation runs.",
)
def get_drift_summary_endpoint(
    db: Session = Depends(get_db),
):
    return get_drift_summary(db=db)

