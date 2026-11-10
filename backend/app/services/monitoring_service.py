"""Continuous Security Monitoring Service (FR-21).

Orchestrates database recording of telemetry events, automated change detection,
adapter data collection runs, monitoring execution tracking, and alert lifecycles
with duplicate prevention.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
import logging
import time
import uuid
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    MonitoringEventRecord,
    MonitoringAlertRecord,
    MonitoringExecutionRecord,
    IntegrationSourceRecord,
    VulnerabilityRecord,
    AssetRecord,
    Dataset,
)
from backend.app.adapters.registry import create_adapter
from backend.app.adapters.base import SourceStatus
from backend.app.engine.monitoring import (
    generate_alert_fingerprint,
    generate_event_fingerprint,
    evaluate_vulnerability_risk,
    evaluate_freshness_status,
    validate_security_record,
    deduplicate_events,
)
from backend.app.engine.risk_refresh import should_trigger_refresh
from backend.app.services.risk_refresh_service import trigger_risk_refresh

logger = logging.getLogger(__name__)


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
        "provenance": {
            "source_id": e.source,
            "data_label": "simulated",
            "imported_at": e.timestamp.isoformat() if e.timestamp else None,
        },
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


def _serialize_execution(ex: MonitoringExecutionRecord) -> dict[str, Any]:
    return {
        "id": ex.id,
        "run_id": ex.run_id,
        "source_id": ex.source_id,
        "trigger_type": ex.trigger_type,
        "status": ex.status,
        "started_at": ex.started_at.isoformat() if ex.started_at else None,
        "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
        "duration_ms": round((ex.completed_at - ex.started_at).total_seconds() * 1000, 2)
        if ex.completed_at and ex.started_at
        else None,
        "records_collected": ex.records_collected,
        "records_processed": ex.records_processed,
        "records_rejected": ex.records_rejected,
        "error_details": ex.error_details,
        "created_at": ex.created_at.isoformat() if ex.created_at else None,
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


def get_event_by_id(db: Session, event_id: str) -> dict[str, Any]:
    """Retrieve a single monitoring event by event_id or primary key."""
    rec = None
    if event_id.isdigit():
        rec = db.query(MonitoringEventRecord).filter(MonitoringEventRecord.id == int(event_id)).first()
    if not rec:
        rec = db.query(MonitoringEventRecord).filter(MonitoringEventRecord.event_id == event_id).first()

    if not rec:
        raise LookupError(f"Monitoring event '{event_id}' not found.")
    return _serialize_event(rec)


def list_events(
    db: Session,
    limit: int = 50,
    offset: int = 0,
    source: str | None = None,
    event_type: str | None = None,
    severity: str | None = None,
    asset_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
) -> list[dict[str, Any]]:
    """List monitoring events with comprehensive multi-criteria filtering."""
    query = db.query(MonitoringEventRecord)
    if source:
        src_recs = db.query(IntegrationSourceRecord).filter(
            (IntegrationSourceRecord.source_id == source) | (IntegrationSourceRecord.name == source)
        ).all()
        candidates = {source}
        for s in src_recs:
            candidates.add(s.source_id)
            candidates.add(s.name)
        query = query.filter(MonitoringEventRecord.source.in_(candidates))
    if event_type:
        query = query.filter(MonitoringEventRecord.event_type == event_type)
    if severity:
        query = query.filter(MonitoringEventRecord.severity == severity.lower())
    if asset_id:
        query = query.filter(
            (MonitoringEventRecord.entity_id == asset_id)
            | (MonitoringEventRecord.entity_id.like(f"%{asset_id}%"))
        )
    if start_time:
        query = query.filter(MonitoringEventRecord.timestamp >= start_time)
    if end_time:
        query = query.filter(MonitoringEventRecord.timestamp <= end_time)

    records = (
        query.order_by(MonitoringEventRecord.timestamp.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_serialize_event(r) for r in records]


def start_monitoring_run(
    db: Session,
    source_id: str | None = None,
    trigger_type: str = "manual",
    max_retries: int = 2,
    auto_refresh_risk: bool = True,
) -> dict[str, Any]:
    """Execute continuous security monitoring run across configured sources (FR-21).

    Features:
    - Multi-source iteration.
    - Graceful error isolation (one source failure doesn't abort others).
    - Retry mechanism with backoff for transient failures.
    - Strict record validation without silent record drops.
    - Deduplication against existing events.
    - Evaluates events to trigger automated risk refresh when risk profile shifts.
    - Persists execution tracking in MonitoringExecutionRecord.
    """
    now = datetime.now(timezone.utc)
    target_source_id = source_id or "ALL"

    # Auto-resolve stale executions older than 10 minutes
    stale_cutoff = now - timedelta(minutes=10)
    stale_runs = (
        db.query(MonitoringExecutionRecord)
        .filter(
            MonitoringExecutionRecord.status == "running",
            MonitoringExecutionRecord.started_at < stale_cutoff,
        )
        .all()
    )
    for sr in stale_runs:
        sr.status = "timed_out"
        sr.completed_at = now
        sr.error_details = "Execution timed out (interrupted or exceeded execution limit)."
    if stale_runs:
        db.commit()

    # Guard against concurrent duplicate monitoring runs on the same source within 5 minutes
    recent_cutoff = now - timedelta(minutes=5)
    active_run = (
        db.query(MonitoringExecutionRecord)
        .filter(
            MonitoringExecutionRecord.source_id == target_source_id,
            MonitoringExecutionRecord.status == "running",
            MonitoringExecutionRecord.started_at >= recent_cutoff,
        )
        .first()
    )
    if active_run:
        return {
            "run_id": active_run.run_id,
            "status": "in_progress",
            "message": f"A monitoring collection run ({active_run.run_id}) is already actively executing for source '{target_source_id}'.",
            "records_collected": 0,
            "records_processed": 0,
            "records_rejected": 0,
            "alerts_created": 0,
            "errors": [],
        }

    run_id = f"RUN-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

    # Determine sources to monitor
    if source_id:
        sources = db.query(IntegrationSourceRecord).filter(
            IntegrationSourceRecord.source_id == source_id
        ).all()
        if not sources and source_id.isdigit():
            sources = db.query(IntegrationSourceRecord).filter(
                IntegrationSourceRecord.id == int(source_id)
            ).all()
        if not sources:
            raise LookupError(f"Integration source '{source_id}' not found.")
    else:
        sources = db.query(IntegrationSourceRecord).filter(
            IntegrationSourceRecord.enabled.is_(True)
        ).all()

    # Create pending execution record
    exec_record = MonitoringExecutionRecord(
        run_id=run_id,
        source_id=target_source_id,
        trigger_type=trigger_type,
        status="running",
        started_at=now,
        records_collected=0,
        records_processed=0,
        records_rejected=0,
    )
    db.add(exec_record)
    db.commit()


    total_collected = 0
    total_processed = 0
    total_rejected = 0
    source_errors: list[str] = []
    rejection_reasons: list[dict[str, Any]] = []
    sources_succeeded = 0
    risk_refresh_triggered = False
    refresh_result: dict[str, Any] | None = None

    # Load existing event fingerprints for deduplication
    existing_fps: set[str] = {
        generate_event_fingerprint({"event_id": e.event_id})
        for e in db.query(MonitoringEventRecord.event_id).all()
    }

    for src in sources:
        cfg = {}
        if src.config_metadata:
            try:
                cfg = json.loads(src.config_metadata)
            except Exception:
                cfg = {}

        try:
            adapter = create_adapter(
                source_id=src.source_id,
                source_type=src.source_type,
                name=src.name,
                config=cfg,
            )
        except Exception as e:
            source_errors.append(f"Source '{src.source_id}' initialization error: {e}")
            src.connection_status = SourceStatus.ERROR.value
            src.last_error = str(e)
            src.updated_at = datetime.now(timezone.utc)
            db.commit()
            continue

        # Retry loop for collection
        success = False
        raw_data: dict[str, Any] = {}
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                raw_data = adapter.fetch_data()
                success = True
                break
            except Exception as e:
                last_exc = e
                time.sleep(0.05 * (2**attempt))

        if not success:
            err_msg = f"Source '{src.source_id}' failed collection after {max_retries + 1} attempts: {last_exc}"
            source_errors.append(err_msg)
            src.connection_status = SourceStatus.ERROR.value
            src.last_error = str(last_exc)
            src.updated_at = datetime.now(timezone.utc)
            db.commit()
            continue

        # Extraction succeeded
        src.connection_status = SourceStatus.CONNECTED.value
        src.last_success_at = datetime.now(timezone.utc)
        src.last_ingested_at = datetime.now(timezone.utc)
        src.last_error = None
        db.commit()
        sources_succeeded += 1

        raw_records = raw_data.get("raw_records", [])
        total_collected += len(raw_records)

        # Normalize records
        try:
            normalized = adapter.normalize_data(raw_data)
        except Exception as e:
            source_errors.append(f"Normalization error for '{src.source_id}': {e}")
            continue

        # Validate each record
        valid_records: list[dict[str, Any]] = []
        for r in normalized:
            is_valid, reason = validate_security_record(r)
            if is_valid:
                valid_records.append(r)
            else:
                total_rejected += 1
                rejection_reasons.append({
                    "record_id": r.get("event_id"),
                    "source": src.source_id,
                    "reason": reason,
                })

        # Deduplicate valid records
        accepted, duplicates = deduplicate_events(valid_records, existing_fingerprints=existing_fps)
        total_rejected += len(duplicates)
        for d in duplicates:
            rejection_reasons.append({
                "record_id": d.get("event_id"),
                "source": src.source_id,
                "reason": "Duplicate event fingerprint detected",
            })

        # Persist accepted events
        should_refresh = False
        refresh_reason = ""

        for ev in accepted:
            event_id = ev.get("event_id") or f"EVT-{uuid.uuid4().hex[:8].upper()}"
            ev_rec = MonitoringEventRecord(
                event_id=event_id,
                event_type=ev.get("event_type", "security_event"),
                severity=ev.get("severity", "info"),
                title=ev.get("title", "Security finding"),
                description=ev.get("description", ""),
                entity_type=ev.get("entity_type", "asset"),
                entity_id=str(ev.get("entity_id", "UNKNOWN")),
                old_value=ev.get("old_value"),
                new_value=ev.get("new_value"),
                source=src.source_id,
            )
            db.add(ev_rec)
            total_processed += 1
            existing_fps.add(generate_event_fingerprint(ev))

            # Check if event affects risk profile
            trig, reason = should_trigger_refresh(ev)
            if trig:
                should_refresh = True
                refresh_reason = reason

        db.commit()

        # If significant risk change detected, trigger continuous risk refresh
        if should_refresh and auto_refresh_risk and not risk_refresh_triggered:
            try:
                refresh_result = trigger_risk_refresh(
                    db=db,
                    scope="portfolio",
                    reason=f"Monitoring Trigger: {refresh_reason}",
                    force=True,
                )
                risk_refresh_triggered = True
            except Exception as re_err:
                logger.warning(f"Continuous risk refresh trigger failed: {re_err}")

    # Determine overall execution status
    if len(sources) == 0:
        overall_status = "success"
    elif sources_succeeded == len(sources):
        overall_status = "success"
    elif sources_succeeded > 0:
        overall_status = "partial"
    else:
        overall_status = "failed"

    completed_at = datetime.now(timezone.utc)
    exec_record.status = overall_status
    exec_record.completed_at = completed_at
    exec_record.records_collected = total_collected
    exec_record.records_processed = total_processed
    exec_record.records_rejected = total_rejected
    if source_errors or rejection_reasons:
        exec_record.error_details = json.dumps({
            "source_errors": source_errors,
            "rejections": rejection_reasons[:20],
        })
    db.commit()
    db.refresh(exec_record)

    # Run scan to update any alert states
    scan_and_generate_alerts(db)

    return {
        "run": _serialize_execution(exec_record),
        "status": overall_status,
        "sources_monitored": len(sources),
        "sources_succeeded": sources_succeeded,
        "records_collected": total_collected,
        "records_processed": total_processed,
        "records_rejected": total_rejected,
        "errors": source_errors,
        "rejection_sample": rejection_reasons[:5],
        "risk_refresh_triggered": risk_refresh_triggered,
        "risk_refresh": refresh_result,
        "executed_at": completed_at.isoformat(),
    }


def get_monitoring_runs(
    db: Session,
    limit: int = 50,
    source_id: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve execution history of monitoring runs."""
    query = db.query(MonitoringExecutionRecord)
    if source_id:
        query = query.filter(
            (MonitoringExecutionRecord.source_id == source_id)
            | (MonitoringExecutionRecord.source_id == "ALL")
        )

    records = query.order_by(MonitoringExecutionRecord.started_at.desc()).limit(limit).all()
    return [_serialize_execution(r) for r in records]


def get_monitoring_run(db: Session, run_id: str) -> dict[str, Any]:
    """Retrieve a single monitoring run execution record."""
    rec = None
    if run_id.isdigit():
        rec = db.query(MonitoringExecutionRecord).filter(MonitoringExecutionRecord.id == int(run_id)).first()
    if not rec:
        rec = db.query(MonitoringExecutionRecord).filter(MonitoringExecutionRecord.run_id == run_id).first()

    if not rec:
        raise LookupError(f"Monitoring run '{run_id}' not found.")
    return _serialize_execution(rec)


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


def get_sources_health_overview(db: Session) -> list[dict[str, Any]]:
    """Compile health indicators across all configured external security sources."""
    sources = db.query(IntegrationSourceRecord).all()
    overview: list[dict[str, Any]] = []

    for s in sources:
        cfg = {}
        if s.config_metadata:
            try:
                cfg = json.loads(s.config_metadata)
            except Exception:
                cfg = {}

        overview.append({
            "source_id": s.source_id,
            "name": s.name,
            "source_type": s.source_type,
            "enabled": s.enabled,
            "connection_status": s.connection_status,
            "last_success_at": s.last_success_at.isoformat() if s.last_success_at else None,
            "last_ingested_at": s.last_ingested_at.isoformat() if s.last_ingested_at else None,
            "last_error": s.last_error,
            "has_endpoint": bool(cfg.get("endpoint") or cfg.get("base_url")),
        })

    return overview


def get_monitoring_status(db: Session) -> dict[str, Any]:
    """Retrieve current system monitoring operational status, executions, and health check."""
    summary = get_monitoring_summary(db)
    recent_events = list_events(db, limit=5)
    active_alerts = list_alerts(db, status="open")[:5]
    last_run = db.query(MonitoringExecutionRecord).order_by(MonitoringExecutionRecord.started_at.desc()).first()

    return {
        "status": "active",
        "health": summary["health_status"],
        "open_alerts": summary["open_alerts"],
        "total_events": summary["total_events"],
        "source_freshness": "active",
        "last_monitoring_run": _serialize_execution(last_run) if last_run else None,
        "monitoring_summary": summary,
        "recent_events": recent_events,
        "top_active_alerts": active_alerts,
    }
