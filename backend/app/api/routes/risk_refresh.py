"""Routes for Continuous Risk Refresh (FR-23).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.risk_refresh_service import (
    trigger_risk_refresh,
    get_latest_assessment,
    get_refresh_history,
    get_risk_trends,
    get_refresh_status,
)

router = APIRouter(prefix="/api/risk", tags=["risk-refresh"])


class RiskRefreshRequest(BaseModel):
    scope: str = Field("portfolio", description="Refresh scope: 'portfolio' or 'asset'")
    asset_id: str | None = Field(None, description="Optional target asset ID (required if scope is asset)")
    reason: str = Field("manual", description="Trigger reason: manual, scheduled, new_vulnerability, etc.")
    force: bool = Field(False, description="Bypass cooldown deduplication")
    seed: int | None = Field(42, description="Simulation RNG seed")
    custom_lef: float | None = Field(None, ge=0.0, le=1.0, description="Optional manual LEF override")
    custom_lm_mean: float | None = Field(None, gt=0.0, description="Optional manual LM mean override")
    custom_lm_std: float | None = Field(None, ge=0.0, description="Optional manual LM std override")


@router.post("/refresh")
def trigger_refresh_endpoint(
    req: RiskRefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    """Trigger manual or scheduled continuous risk refresh (FR-23)."""
    try:
        scope = req.scope if req else "portfolio"
        asset_id = req.asset_id if req else None
        reason = req.reason if req else "manual"
        force = req.force if req else False
        seed = req.seed if req else 42
        custom_lef = req.custom_lef if req else None
        custom_lm_mean = req.custom_lm_mean if req else None
        custom_lm_std = req.custom_lm_std if req else None

        if scope == "asset" and not asset_id:
            raise HTTPException(status_code=400, detail="asset_id is required when scope is 'asset'.")

        return trigger_risk_refresh(
            db=db,
            scope=scope,
            asset_id=asset_id,
            reason=reason,
            force=force,
            seed=seed,
            custom_lef=custom_lef,
            custom_lm_mean=custom_lm_mean,
            custom_lm_std=custom_lm_std,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re:
        raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Risk refresh execution failed: {str(e)}")


@router.post("/refresh/portfolio")
def trigger_portfolio_refresh_endpoint(
    reason: str = Query("manual", description="Trigger reason"),
    force: bool = Query(True, description="Force refresh ignoring cooldown"),
    db: Session = Depends(get_db),
):
    """Trigger risk refresh for the entire asset portfolio."""
    try:
        return trigger_risk_refresh(
            db=db,
            scope="portfolio",
            reason=reason,
            force=force,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Portfolio risk refresh failed: {str(e)}")


@router.post("/refresh/asset/{asset_id}")
def trigger_asset_refresh_endpoint(
    asset_id: str = Path(..., description="Target asset ID"),
    reason: str = Query("manual_asset_refresh", description="Trigger reason"),
    force: bool = Query(True, description="Force refresh ignoring cooldown"),
    db: Session = Depends(get_db),
):
    """Trigger risk refresh for an individual asset."""
    try:
        return trigger_risk_refresh(
            db=db,
            scope="asset",
            asset_id=asset_id,
            reason=reason,
            force=force,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Asset risk refresh failed: {str(e)}")


@router.get("/refresh/status")
def get_refresh_status_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve operational status and summary of continuous risk refresh."""
    return get_refresh_status(db=db)


@router.get("/refresh/history")
def get_refresh_history_endpoint(
    limit: int = Query(50, ge=1, le=200, description="Max execution records"),
    scope: str | None = Query(None, description="Filter by scope: portfolio or asset"),
    asset_id: str | None = Query(None, description="Filter by target asset ID"),
    db: Session = Depends(get_db),
):
    """Retrieve execution history of risk refresh calculations."""
    history = get_refresh_history(db=db, limit=limit, scope=scope, asset_id=asset_id)
    return {"history": history, "total": len(history)}


@router.get("/refresh/trends")
def get_risk_trends_endpoint(
    asset_id: str | None = Query(None, description="Optional asset ID filter"),
    limit: int = Query(20, ge=2, le=100, description="Max data points"),
    db: Session = Depends(get_db),
):
    """Retrieve historical risk assessment snapshots to visualize trends over time."""
    trends = get_risk_trends(db=db, asset_id=asset_id, limit=limit)
    return {"trends": trends, "total": len(trends)}


@router.get("/assessments/latest")
def get_latest_assessment_endpoint(
    asset_id: str | None = Query(None, description="Optional asset ID"),
    db: Session = Depends(get_db),
):
    """Retrieve the latest validated risk assessment snapshot."""
    try:
        return get_latest_assessment(db=db, asset_id=asset_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))

