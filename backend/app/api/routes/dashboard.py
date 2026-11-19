"""Routes for Executive and Technical Dashboards (FR-29 & FR-30).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.dashboard_service import (
    get_executive_dashboard,
    get_technical_dashboard,
    get_overview_dashboard,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/executive")
def executive_dashboard_endpoint(
    assessment_id: int | None = Query(None, description="Optional specific assessment ID"),
    scenario_id: str | None = Query(None, description="Optional scenario ID"),
    db: Session = Depends(get_db),
):
    """Retrieve executive risk quantification dashboard metrics (FR-29)."""
    return get_executive_dashboard(db=db, assessment_id=assessment_id, scenario_id=scenario_id)


@router.get("/technical")
def technical_dashboard_endpoint(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    criticality: str | None = Query(None, description="Filter assets by criticality"),
    internet_exposed: bool | None = Query(None, description="Filter assets by exposure"),
    cve_id: str | None = Query(None, description="Search vulnerabilities by CVE ID substring"),
    is_kev: bool | None = Query(None, description="Filter vulnerabilities by CISA KEV status"),
    source: str | None = Query(None, description="Filter by data source"),
    db: Session = Depends(get_db),
):
    """Retrieve detailed technical dashboard telemetry, freshness, and assumptions (FR-30)."""
    return get_technical_dashboard(
        db=db,
        page=page,
        page_size=page_size,
        criticality=criticality,
        internet_exposed=internet_exposed,
        cve_id=cve_id,
        is_kev=is_kev,
        source=source,
    )


@router.get("/overview")
def dashboard_overview_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve General Risk and Inventory Overview (FR-01)."""
    return get_overview_dashboard(db=db)


@router.get("")
def general_dashboard_overview(
    db: Session = Depends(get_db),
):
    """Combined dashboard overview endpoint for backwards compatibility (FR-01, FR-29, FR-30)."""
    overview_data = get_overview_dashboard(db=db)
    exec_data = get_executive_dashboard(db=db)
    tech_data = get_technical_dashboard(db=db, page=1, page_size=5)
    return {
        "status": "success",
        "timestamp": exec_data.get("timestamp"),
        "overview": overview_data,
        "executive": exec_data,
        "technical_summary": tech_data,
        "technical_sample": tech_data,
    }
