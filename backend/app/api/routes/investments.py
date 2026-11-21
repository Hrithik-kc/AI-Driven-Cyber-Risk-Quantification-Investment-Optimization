"""
Routes for investments. Keep thin: parse -> service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.optimization_service import run_portfolio_optimization

router = APIRouter(prefix="/investments", tags=["investments"])


class OptimizeInvestmentRequest(BaseModel):
    budget: float = Field(..., ge=0, description="Available budget ceiling ($)")
    baseline_eal: float | None = Field(None, ge=0, description="Optional override for baseline EAL")
    mandatory_controls: list[int | str] | None = Field(
        None, description="IDs of candidate controls that must be selected"
    )
    excluded_controls: list[int | str] | None = Field(
        None, description="IDs of candidate controls that must NOT be selected"
    )
    dependencies: dict[str, list[str]] | None = Field(
        None, description="Prerequisite dependencies (child_id -> list of parent_ids)"
    )


class ControlItemOut(BaseModel):
    id: int | str
    name: str
    cost: float
    effectiveness: float
    rationale: str | None = None

    model_config = {"from_attributes": True}


class OptimizeInvestmentResponse(BaseModel):
    status: str
    is_feasible: bool = True
    selected_controls: list[ControlItemOut] = []
    total_cost: float
    remaining_budget: float
    baseline_eal: float
    residual_eal: float
    estimated_eal_reduction: float
    baseline_var: float | None = None
    residual_var: float | None = None
    var_reduction: float | None = None
    baseline_cvar: float | None = None
    residual_cvar: float | None = None
    cvar_reduction: float | None = None
    rationale: str | None = None
    infeasibility_reason: str | None = None
    rosi: float | None = 0.0
    net_benefit: float | None = 0.0
    diminishing_returns: list[Any] | None = []


@router.post("/optimize", response_model=OptimizeInvestmentResponse)
def optimize_investments_endpoint(
    req: OptimizeInvestmentRequest,
    db: Session = Depends(get_db),
):
    """Select feasible control portfolio under a budget to minimize modeled residual EAL."""
    try:
        result = run_portfolio_optimization(
            db=db,
            budget=req.budget,
            baseline_eal=req.baseline_eal,
            mandatory_controls=req.mandatory_controls,
            excluded_controls=req.excluded_controls,
            dependencies=req.dependencies,
        )
        return OptimizeInvestmentResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
