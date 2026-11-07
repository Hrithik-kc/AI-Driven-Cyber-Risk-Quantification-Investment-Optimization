"""Routes for Continuous Security Monitoring (FR-21).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.monitoring_service import (
    record_event,
    list_events,
    list_alerts,
    acknowledge_alert,
    resolve_alert,
    scan_and_generate_alerts,
    get_monitoring_summary,
    get_monitoring_status,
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


@router.get("/events")
def list_events_endpoint(
    limit: int = Query(50, ge=1, le=200, description="Max events to return"),
    event_type: str | None = Query(None, description="Filter by event type"),
    severity: str | None = Query(None, description="Filter by severity"),
    db: Session = Depends(get_db),
):
    """List recorded monitoring events chronologically."""
    events = list_events(db=db, limit=limit, event_type=event_type, severity=severity)
    return {"events": events, "total": len(events)}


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
