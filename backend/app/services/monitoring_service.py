"""Continuous Security Monitoring Service (FR-21).

Orchestrates database recording of telemetry events, automated change detection,
and persistent alert lifecycle management with duplicate prevention.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import uuid
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    MonitoringEventRecord,
    MonitoringAlertRecord,
    VulnerabilityRecord,
    AssetRecord,
    Dataset,
)
from backend.app.engine.monitoring import (
    generate_alert_fingerprint,
    evaluate_vulnerability_risk,
    evaluate_freshness_status,
)


def _serialize_event(e: MonitoringEventRecord) -> dict[str, Any]:
    return {
        "id": e.id,
        "event_id": e.event_id,
        "event_type": e.event_type,
        "severity": e.severity,
        "title": e.title,
        "description": e.description,
        "entity_type": e.entity_type,
        "entity_id": e.entity_id,
        "old_value": e.old_value,
        "new_value": e.new_value,
        "source": e.source,
        "timestamp": e.timestamp.isoformat() if e.timestamp else None,
    }


def _serialize_alert(a: MonitoringAlertRecord) -> dict[str, Any]:
    return {
        "id": a.id,
        "alert_id": a.alert_id,
        "alert_type": a.alert_type,
        "severity": a.severity,
        "title": a.title,
        "message": a.message,
        "entity_type": a.entity_type,
        "entity_id": a.entity_id,
        "status": a.status,
        "fingerprint": a.fingerprint,
        "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
        "acknowledged_by": a.acknowledged_by,
        "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        "resolved_by": a.resolved_by,
        "resolution_notes": a.resolution_notes,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


def record_event(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Record a new monitoring event and optionally generate corresponding alert."""
    event_id = data.get("event_id") or f"EVT-{uuid.uuid4().hex[:8].upper()}"
    rec = MonitoringEventRecord(
        event_id=event_id,
        event_type=data["event_type"],
        severity=data.get("severity", "info"),
        title=data["title"],
        description=data["description"],
        entity_type=data["entity_type"],
        entity_id=str(data["entity_id"]),
        old_value=data.get("old_value"),
        new_value=data.get("new_value"),
        source=data.get("source", "ContinuousMonitor"),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize_event(rec)


def list_events(
    db: Session,
    limit: int = 50,
    event_type: str | None = None,
    severity: str | None = None,
) -> list[dict[str, Any]]:
    """List monitoring events ordered by timestamp descending."""
    query = db.query(MonitoringEventRecord)
    if event_type:
        query = query.filter(MonitoringEventRecord.event_type == event_type)
    if severity:
        query = query.filter(MonitoringEventRecord.severity == severity)

    records = query.order_by(MonitoringEventRecord.timestamp.desc()).limit(limit).all()
    return [_serialize_event(r) for r in records]


def list_alerts(
    db: Session,
    status: str | None = None,
    severity: str | None = None,
    entity_type: str | None = None,
) -> list[dict[str, Any]]:
    """List monitoring alerts ordered by created_at descending."""
    query = db.query(MonitoringAlertRecord)
    if status:
        query = query.filter(MonitoringAlertRecord.status == status)
    if severity:
        query = query.filter(MonitoringAlertRecord.severity == severity)
    if entity_type:
        query = query.filter(MonitoringAlertRecord.entity_type == entity_type)

    records = query.order_by(MonitoringAlertRecord.created_at.desc()).all()
    return [_serialize_alert(r) for r in records]


def scan_and_generate_alerts(db: Session) -> dict[str, Any]:
    """Scan current assets, vulnerabilities, and data sources to generate alerts without duplicates."""
    alerts_created = 0
    now = datetime.now(timezone.utc)

    # 1. Scan Vulnerabilities linked to Assets
    vulns = db.query(VulnerabilityRecord).filter(VulnerabilityRecord.is_current.is_(True)).all()
    # Cache assets by asset_id
    assets = {a.asset_id: a for a in db.query(AssetRecord).filter(AssetRecord.is_current.is_(True)).all()}

    for v in vulns:
        asset = assets.get(v.asset_id)
        crit = asset.criticality if asset else "Medium"
        exposed = asset.internet_exposed if asset else False

        eval_res = evaluate_vulnerability_risk(
            cve_id=v.cve_id,
            cvss_score=v.cvss_score,
            is_kev=v.known_exploited,
            asset_criticality=crit,
            internet_exposed=exposed,
        )

        if eval_res:
            fingerprint = generate_alert_fingerprint(
                entity_type="vulnerability",
                entity_id=f"{v.cve_id}:{v.asset_id}",
                alert_type=eval_res["alert_type"],
            )

            # Prevent duplicate if an open or acknowledged alert with same fingerprint exists
            existing = db.query(MonitoringAlertRecord).filter(
                MonitoringAlertRecord.fingerprint == fingerprint,
                MonitoringAlertRecord.status.in_(["open", "acknowledged"]),
            ).first()

            if not existing:
                alert = MonitoringAlertRecord(
                    alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                    alert_type=eval_res["alert_type"],
                    severity=eval_res["severity"],
                    title=eval_res["title"],
                    message=eval_res["message"],
                    entity_type="vulnerability",
                    entity_id=f"{v.cve_id}:{v.asset_id}",
                    status="open",
                    fingerprint=fingerprint,
                )
                db.add(alert)
                alerts_created += 1

    # 2. Scan Data Sources for Stale Ingestion
    datasets = db.query(Dataset).order_by(Dataset.imported_at.desc()).all()
    seen_sources: set[str] = set()
    for d in datasets:
        if d.source_name not in seen_sources:
            seen_sources.add(d.source_name)
            imp_at = d.imported_at
            if imp_at:
                if imp_at.tzinfo is None:
                    imp_at = imp_at.replace(tzinfo=timezone.utc)
                hours_elapsed = (now - imp_at).total_seconds() / 3600.0
                stale_eval = evaluate_freshness_status(hours_elapsed)
                if stale_eval:
                    fingerprint = generate_alert_fingerprint(
                        entity_type="source",
                        entity_id=d.source_name,
                        alert_type=stale_eval["alert_type"],
                    )
                    existing = db.query(MonitoringAlertRecord).filter(
                        MonitoringAlertRecord.fingerprint == fingerprint,
                        MonitoringAlertRecord.status.in_(["open", "acknowledged"]),
                    ).first()

                    if not existing:
                        alert = MonitoringAlertRecord(
                            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                            alert_type=stale_eval["alert_type"],
                            severity=stale_eval["severity"],
                            title=f"{d.source_name}: {stale_eval['title']}",
                            message=stale_eval["message"],
                            entity_type="source",
                            entity_id=d.source_name,
                            status="open",
                            fingerprint=fingerprint,
                        )
                        db.add(alert)
                        alerts_created += 1

    db.commit()
    return {
        "alerts_created": alerts_created,
        "new_alerts_created": alerts_created,
        "timestamp": now.isoformat(),
        "scanned_at": now.isoformat(),
    }


def acknowledge_alert(db: Session, alert_id: str, user: str = "SecOps") -> dict[str, Any]:
    """Acknowledge an active security alert."""
    alert = db.query(MonitoringAlertRecord).filter(
        (MonitoringAlertRecord.alert_id == alert_id) | (MonitoringAlertRecord.id == alert_id if alert_id.isdigit() else False)
    ).first()

    if not alert:
        raise LookupError(f"Alert '{alert_id}' not found.")

    alert.status = "acknowledged"
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.acknowledged_by = user
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert)


def resolve_alert(db: Session, alert_id: str, user: str = "SecOps", notes: str | None = None) -> dict[str, Any]:
    """Resolve an active or acknowledged alert."""
    alert = db.query(MonitoringAlertRecord).filter(
        (MonitoringAlertRecord.alert_id == alert_id) | (MonitoringAlertRecord.id == alert_id if alert_id.isdigit() else False)
    ).first()

    if not alert:
        raise LookupError(f"Alert '{alert_id}' not found.")

    alert.status = "resolved"
    alert.resolved_at = datetime.now(timezone.utc)
    alert.resolved_by = user
    alert.resolution_notes = notes or "Resolved after investigation/remediation."
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert)


def get_monitoring_summary(db: Session) -> dict[str, Any]:
    """Compile summary metrics of events, alerts, and system monitoring health."""
    total_events = db.query(MonitoringEventRecord).count()
    alerts = db.query(MonitoringAlertRecord).all()

    by_status = {"open": 0, "acknowledged": 0, "resolved": 0}
    by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}

    for a in alerts:
        by_status[a.status] = by_status.get(a.status, 0) + 1
        if a.status in ["open", "acknowledged"]:
            by_severity[a.severity] = by_severity.get(a.severity, 0) + 1

    health_status = "healthy"
    if by_severity["critical"] > 0:
        health_status = "critical"
    elif by_severity["high"] > 0:
        health_status = "warning"

    return {
        "health_status": health_status,
        "health_indicator": health_status,
        "total_events": total_events,
        "total_alerts": len(alerts),
        "open_alerts": by_status["open"],
        "acknowledged_alerts": by_status["acknowledged"],
        "resolved_alerts": by_status["resolved"],
        "active_alerts_by_severity": by_severity,
        "severity_breakdown": by_severity,
        "last_checked": datetime.now(timezone.utc).isoformat(),
    }


def get_monitoring_status(db: Session) -> dict[str, Any]:
    """Retrieve current system monitoring operational status and health check."""
    summary = get_monitoring_summary(db)
    recent_events = list_events(db, limit=5)
    active_alerts = list_alerts(db, status="open")[:5]

    return {
        "status": "active",
        "health": summary["health_status"],
        "open_alerts": summary["open_alerts"],
        "total_events": summary["total_events"],
        "source_freshness": "active",
        "monitoring_summary": summary,
        "recent_events": recent_events,
        "top_active_alerts": active_alerts,
    }
