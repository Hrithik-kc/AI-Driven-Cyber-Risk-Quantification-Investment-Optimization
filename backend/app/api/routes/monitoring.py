"""Routes for Continuous Security Monitoring (FR-21).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.monitoring_service import (
    record_event,
    list_events,
    get_event_by_id,
    list_alerts,
    acknowledge_alert,
    resolve_alert,
    scan_and_generate_alerts,
    get_monitoring_summary,
    get_monitoring_status,
    start_monitoring_run,
    get_monitoring_runs,
    get_monitoring_run,
    get_sources_health_overview,
)

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


class AcknowledgeRequest(BaseModel):
    user: str = Field("SecOps", description="User or role acknowledging the alert")


class ResolveRequest(BaseModel):
    user: str = Field("SecOps", description="User or role resolving the alert")
    notes: str | None = Field(None, description="Resolution rationale or remediation ticket reference")


class RecordEventRequest(BaseModel):
    event_type: str = Field(..., description="Event type identifier")
    severity: str = Field("info", description="Severity (critical, high, medium, low, info)")
    title: str = Field(..., description="Short event title")
    description: str = Field(..., description="Detailed description")
    entity_type: str = Field(..., description="Entity category (asset, vulnerability, control, source)")
    entity_id: str = Field(..., description="Target entity ID")
    old_value: str | None = Field(None, description="Previous state or value")
    new_value: str | None = Field(None, description="New state or value")
    source: str = Field("ContinuousMonitor", description="Detecting subsystem or adapter")


class MonitoringRunRequest(BaseModel):
    source_id: str | None = Field(None, description="Optional specific source ID (runs all enabled sources if None)")
    trigger_type: str = Field("manual", description="Trigger type: manual, scheduled, event")
    max_retries: int = Field(2, ge=0, le=5, description="Maximum retries for failed sources")
    auto_refresh_risk: bool = Field(True, description="Automatically trigger risk refresh if profile changes")


@router.get("/status")
def get_status_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve operational health, status, and recent activity from continuous monitoring."""
    return get_monitoring_status(db=db)


@router.get("/summary")
def get_summary_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve summarized counts of open alerts by severity, total events, and health indicator."""
    return get_monitoring_summary(db=db)


@router.post("/runs")
def trigger_monitoring_run_endpoint(
    req: MonitoringRunRequest | None = None,
    db: Session = Depends(get_db),
):
    """Execute continuous security monitoring run across configured security sources."""
    try:
        source_id = req.source_id if req else None
        trigger_type = req.trigger_type if req else "manual"
        max_retries = req.max_retries if req else 2
        auto_refresh = req.auto_refresh_risk if req else True

        return start_monitoring_run(
            db=db,
            source_id=source_id,
            trigger_type=trigger_type,
            max_retries=max_retries,
            auto_refresh_risk=auto_refresh,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Monitoring run failed: {str(e)}")


@router.get("/runs")
def list_monitoring_runs_endpoint(
    limit: int = Query(50, ge=1, le=200, description="Max runs to return"),
    source_id: str | None = Query(None, description="Filter by source ID"),
    db: Session = Depends(get_db),
):
    """Retrieve execution history of monitoring runs."""
    runs = get_monitoring_runs(db=db, limit=limit, source_id=source_id)
    return {"runs": runs, "total": len(runs)}


@router.get("/runs/{run_id}")
def get_monitoring_run_endpoint(
    run_id: str = Path(..., description="Monitoring run ID"),
    db: Session = Depends(get_db),
):
    """Retrieve specific monitoring run execution details."""
    try:
        return get_monitoring_run(db=db, run_id=run_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.get("/sources/health")
def get_sources_health_endpoint(
    db: Session = Depends(get_db),
):
    """Retrieve monitoring health overview across all configured external sources."""
    sources = get_sources_health_overview(db=db)
    return {"sources": sources, "total": len(sources)}


@router.get("/events")
def list_events_endpoint(
    limit: int = Query(50, ge=1, le=200, description="Max events to return"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    source: str | None = Query(None, description="Filter by source name"),
    event_type: str | None = Query(None, description="Filter by event type"),
    severity: str | None = Query(None, description="Filter by severity"),
    asset_id: str | None = Query(None, description="Filter by asset entity ID"),
    start_time: datetime | None = Query(None, description="ISO timestamp start filter"),
    end_time: datetime | None = Query(None, description="ISO timestamp end filter"),
    db: Session = Depends(get_db),
):
    """List recorded monitoring events chronologically with multi-criteria filters."""
    events = list_events(
        db=db,
        limit=limit,
        offset=offset,
        source=source,
        event_type=event_type,
        severity=severity,
        asset_id=asset_id,
        start_time=start_time,
        end_time=end_time,
    )
    return {"events": events, "total": len(events)}


@router.get("/events/{event_id}")
def get_event_endpoint(
    event_id: str = Path(..., description="Event ID or primary key"),
    db: Session = Depends(get_db),
):
    """Retrieve individual monitoring event details."""
    try:
        return get_event_by_id(db=db, event_id=event_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.post("/events")
def record_event_endpoint(
    req: RecordEventRequest,
    db: Session = Depends(get_db),
):
    """Record an audit or telemetry monitoring event."""
    try:
        return record_event(db=db, data=req.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to record event: {str(e)}")


@router.get("/alerts")
def list_alerts_endpoint(
    status: str | None = Query(None, description="Filter by status (open, acknowledged, resolved)"),
    severity: str | None = Query(None, description="Filter by severity (critical, high, medium, low)"),
    entity_type: str | None = Query(None, description="Filter by entity type"),
    db: Session = Depends(get_db),
):
    """List persistent security alerts with optional filters."""
    alerts = list_alerts(db=db, status=status, severity=severity, entity_type=entity_type)
    return {"alerts": alerts, "total": len(alerts)}


@router.post("/scan")
def trigger_scan_endpoint(
    db: Session = Depends(get_db),
):
    """Trigger an immediate monitoring scan across vulnerabilities, assets, and sources."""
    try:
        return scan_and_generate_alerts(db=db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute monitoring scan: {str(e)}")


@router.post("/alerts/{id}/acknowledge")
def acknowledge_alert_endpoint(
    id: str = Path(..., description="Alert ID or primary key"),
    req: AcknowledgeRequest | None = None,
    db: Session = Depends(get_db),
):
    """Acknowledge an open security alert."""
    try:
        user = req.user if req else "SecOps"
        return acknowledge_alert(db=db, alert_id=id, user=user)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.post("/alerts/{id}/resolve")
def resolve_alert_endpoint(
    id: str = Path(..., description="Alert ID or primary key"),
    req: ResolveRequest | None = None,
    db: Session = Depends(get_db),
):
    """Resolve an open or acknowledged security alert."""
    try:
        user = req.user if req else "SecOps"
        notes = req.notes if req else None
        return resolve_alert(db=db, alert_id=id, user=user, notes=notes)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
