"""
FastAPI route controller for Machine Learning Risk Prediction (FR-08, FR-09).

Thin HTTP layer only: parses request -> delegates to ml_service -> returns response.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.services.ml_service import (
    predict_single_vulnerability,
    predict_vulnerabilities_batch,
    get_model_info,
)

router = APIRouter(prefix="/api/ml", tags=["Machine Learning"])


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class VulnerabilityPredictRequest(BaseModel):
    cve_id: str | None = Field(None, example="CVE-2024-21413", description="Optional CVE identifier")
    cvss_score: float = Field(..., ge=0.0, le=10.0, example=9.8, description="CVSS v3 base score (0.0 to 10.0)")
    is_kev: bool = Field(False, example=True, description="True if vulnerability is in CISA KEV catalog")
    age_in_days: int = Field(30, ge=0, example=45, description="Days elapsed since vulnerability disclosure")


class BatchPredictRequest(BaseModel):
    findings: list[VulnerabilityPredictRequest] = Field(
        ...,
        min_length=1,
        description="List of vulnerability findings to assess",
    )


class VulnerabilityPredictResponse(BaseModel):
    cve_id: str
    cvss_score: float
    is_kev: bool
    age_in_days: int
    predicted_lef: float
    risk_level: str
    risk_drivers: dict[str, Any]
    model_version: str | None = None
    disclaimer: str | None = None


class PortfolioSummary(BaseModel):
    count: int
    mean_lef: float
    max_lef: float
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int


class BatchPredictResponse(BaseModel):
    predictions: list[VulnerabilityPredictResponse]
    summary: PortfolioSummary
    model_version: str
    disclaimer: str


class ModelInfoResponse(BaseModel):
    model_name: str
    version: str
    algorithm: str
    target: str
    features: list[str]
    metrics: dict[str, float]
    feature_importances: dict[str, float]
    disclaimer: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/predict",
    response_model=VulnerabilityPredictResponse,
    summary="Predict Loss Event Frequency for a single vulnerability",
)
def predict_vulnerability(req: VulnerabilityPredictRequest):
    """Predict annual exploitation probability (LEF) based on CVSS, CISA KEV, and age."""
    try:
        return predict_single_vulnerability(
            cvss_score=req.cvss_score,
            is_kev=req.is_kev,
            age_in_days=req.age_in_days,
            cve_id=req.cve_id,
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference error: {type(e).__name__}: {str(e)}",
        )


@router.post(
    "/predict-batch",
    response_model=BatchPredictResponse,
    summary="Batch predict LEF and aggregate portfolio risk for multiple vulnerabilities",
)
def predict_vulnerabilities(req: BatchPredictRequest):
    """Predict LEF for multiple vulnerabilities and calculate aggregate portfolio risk drivers."""
    try:
        findings_data = [item.model_dump() for item in req.findings]
        return predict_vulnerabilities_batch(findings_data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch inference error: {type(e).__name__}: {str(e)}",
        )


@router.get(
    "/model-info",
    response_model=ModelInfoResponse,
    summary="Retrieve ML model metadata, held-out evaluation metrics, and disclaimers",
)
def get_ml_model_info():
    """Return model specification, version, features, held-out evaluation metrics, and PRD disclaimers."""
    try:
        return get_model_info()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve model metadata: {str(e)}",
        )
