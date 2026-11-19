"""
Routes for Business Impact & Operational Downtime Analysis (FR-25).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.business_impact_service import (
    calculate_impact_direct,
    calculate_impact_from_db,
    get_business_services_overview,
)

router = APIRouter(prefix="/api/business-impact", tags=["business-impact"])


class DirectImpactRequest(BaseModel):
    outage_hours: float = Field(..., ge=0.0, description="Outage duration in hours")
    hourly_cost: float = Field(..., ge=0.0, description="Downtime cost per hour (INR)")
    direct_loss: float = Field(0.0, ge=0.0, description="Direct incident loss (INR)")
    already_in_loss_magnitude: bool = Field(
        False, description="True if downtime is already included in baseline incident loss magnitude"
    )
    cost_categories: list[str] | dict[str, float] | None = Field(
        None, description="Optional cost category breakdown"
    )
    asset_id: str | None = Field(None, description="Optional asset identifier")
    service_id: str | None = Field(None, description="Optional business service identifier")
    criticality: str = Field("Medium", description="Asset or service criticality")
    integrate_risk: bool = Field(False, description="Whether to simulate Monte Carlo risk integration")
    lef: float | None = Field(None, ge=0.0, le=1.0, description="Loss Event Frequency for risk simulation")
    base_lm_mean: float | None = Field(None, gt=0.0, description="Baseline mean loss magnitude")
    base_lm_std: float = Field(0.0, ge=0.0, description="Baseline lognormal standard deviation")
    iterations: int = Field(10000, ge=100, le=100000)
    random_seed: int | None = Field(42, description="Simulation seed")


@router.post("/calculate")
def calculate_business_impact_endpoint(
    req: DirectImpactRequest,
):
    """Calculate operational downtime financial impact, prevent double-counting, and evaluate risk integration."""
    try:
        res = calculate_impact_direct(
            outage_hours=req.outage_hours,
            hourly_cost=req.hourly_cost,
            direct_loss=req.direct_loss,
            already_in_loss_magnitude=req.already_in_loss_magnitude,
            cost_categories=req.cost_categories,
            asset_id=req.asset_id,
            service_id=req.service_id,
            criticality=req.criticality,
            integrate_risk=req.integrate_risk,
            lef=req.lef,
            base_lm_mean=req.base_lm_mean,
            base_lm_std=req.base_lm_std,
            iterations=req.iterations,
            random_seed=req.random_seed,
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Business impact calculation failed: {str(e)}")


@router.get("/services")
def list_business_services_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve all current business services and criticality relationships."""
    services = get_business_services_overview(db)
    return {"services": services, "total": len(services)}


@router.get("/summary")
def get_business_impact_summary_endpoint(
    scenario_id: str | None = Query(None, description="Optional scenario ID filter"),
    service_id: str | None = Query(None, description="Optional service ID filter"),
    asset_id: str | None = Query(None, description="Optional asset ID filter"),
    integrate_risk: bool = Query(False, description="Integrate with latest assessment"),
    db: Session = Depends(get_db),
):
    """Calculate aggregated downtime losses and business impact from stored assumptions."""
    try:
        res = calculate_impact_from_db(
            db=db,
            scenario_id=scenario_id,
            service_id=service_id,
            asset_id=asset_id,
            integrate_with_latest_assessment=integrate_risk,
        )
        return res
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate business impact summary: {str(e)}")
