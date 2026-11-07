"""Continuous Risk Refresh Service (FR-23).

Orchestrates automatic and on-demand risk recalculations using the existing
Monte Carlo risk simulation engine, tracks execution history, and maintains
historical risk assessment audit trails without corrupting prior valid data.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
import logging
import uuid
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    Assessment,
    RiskRefreshRecord,
    AssetRecord,
    VulnerabilityRecord,
    IncidentAssumptionRecord,
)
from backend.app.engine.math_engine import run_monte_carlo
from backend.app.engine.risk_refresh import (
    calculate_asset_risk_impact,
    evaluate_risk_change,
)

logger = logging.getLogger(__name__)


def _serialize_assessment(a: Assessment) -> dict[str, Any]:
    return {
        "id": a.id,
        "timestamp": a.timestamp.isoformat() if a.timestamp else None,
        "lef": a.lef,
        "lm_mean": a.lm_mean,
        "lm_std": a.lm_std,
        "eal": a.eal,
        "var_95": a.var_95,
        "cvar_95": a.cvar_95,
        "asset_id": a.asset_id,
        "is_latest": a.is_latest,
        "trigger_reason": a.trigger_reason,
        "refresh_id": a.refresh_id,
    }


def _serialize_refresh_record(r: RiskRefreshRecord) -> dict[str, Any]:
    details_dict = {}
    if r.details:
        try:
            details_dict = json.loads(r.details)
        except Exception:
            details_dict = {"raw": r.details}

    return {
        "id": r.id,
        "refresh_id": r.refresh_id,
        "assessment_id": r.assessment_id,
        "asset_id": r.asset_id,
        "scope": r.scope,
        "trigger_reason": r.trigger_reason,
        "status": r.status,
        "execution_status": r.status,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        "duration_ms": round((r.completed_at - r.started_at).total_seconds() * 1000, 2)
        if r.completed_at and r.started_at
        else None,
        "previous_metrics": {
            "eal": r.previous_eal,
            "var_95": r.previous_var_95,
            "cvar_95": r.previous_cvar_95,
        },
        "updated_metrics": {
            "eal": r.updated_eal,
            "var_95": r.updated_var_95,
            "cvar_95": r.updated_cvar_95,
        },
        "details": details_dict,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def trigger_risk_refresh(
    db: Session,
    scope: str = "portfolio",
    asset_id: str | None = None,
    reason: str = "manual",
    force: bool = False,
    seed: int | None = 42,
    custom_lef: float | None = None,
    custom_lm_mean: float | None = None,
    custom_lm_std: float | None = None,
) -> dict[str, Any]:
    """Execute risk refresh recalculating EAL, VaR-95%, and CVaR-95% using the existing risk engine.

    MANDATORY RULE: If recalculation fails, previous valid risk assessment MUST be preserved.
    """
    now = datetime.now(timezone.utc)
    refresh_id = f"REF-{scope.upper()[:4]}-{uuid.uuid4().hex[:8].upper()}"

    # 1. Cooldown / Duplicate Refresh Prevention
    if not force:
        cutoff = now - timedelta(seconds=5)
        recent = db.query(RiskRefreshRecord).filter(
            RiskRefreshRecord.scope == scope,
            RiskRefreshRecord.trigger_reason == reason,
            RiskRefreshRecord.started_at >= cutoff,
            RiskRefreshRecord.status == "success",
        ).first()
        if recent:
            # Skip duplicate refresh within cooldown
            return {
                "refresh_id": refresh_id,
                "status": "skipped",
                "message": "Duplicate refresh request within cooldown window.",
                "reused_refresh_id": recent.refresh_id,
                "latest_assessment_id": recent.assessment_id,
            }

    # 2. Retrieve Previous Assessment Baseline
    query = db.query(Assessment)
    if asset_id:
        prev_assess = query.filter(Assessment.asset_id == asset_id).order_by(Assessment.timestamp.desc()).first()
    else:
        prev_assess = query.filter(Assessment.asset_id.is_(None)).order_by(Assessment.timestamp.desc()).first()
        if not prev_assess:
            prev_assess = query.order_by(Assessment.timestamp.desc()).first()

    prev_metrics = {
        "eal": prev_assess.eal if prev_assess else 0.0,
        "var_95": prev_assess.var_95 if prev_assess else 0.0,
        "cvar_95": prev_assess.cvar_95 if prev_assess else 0.0,
    }

    # 3. Determine Model Parameters (LEF, LM mean, LM std)
    if custom_lef is not None and custom_lm_mean is not None:
        calc_lef = float(custom_lef)
        calc_lm_mean = float(custom_lm_mean)
        calc_lm_std = float(custom_lm_std or (prev_assess.lm_std if prev_assess else 0.5))
    elif scope == "asset" and asset_id:
        asset = db.query(AssetRecord).filter(
            AssetRecord.asset_id == asset_id,
            AssetRecord.is_current.is_(True),
        ).first()
        if not asset:
            raise LookupError(f"Asset '{asset_id}' not found in active inventory.")

        vulns = db.query(VulnerabilityRecord).filter(
            VulnerabilityRecord.asset_id == asset_id,
            VulnerabilityRecord.is_current.is_(True),
        ).all()
        vuln_dicts = [
            {"cvss_score": v.cvss_score, "known_exploited": v.known_exploited}
            for v in vulns
        ]

        base_lef = prev_assess.lef if prev_assess else 0.2
        base_lm = prev_assess.lm_mean if prev_assess else 100_000.0
        base_std = prev_assess.lm_std if prev_assess else 0.5

        calc_lef, calc_lm_mean, calc_lm_std = calculate_asset_risk_impact(
            asset_value=asset.asset_value_inr or 250_000.0,
            vulnerabilities=vuln_dicts,
            baseline_lef=base_lef,
            baseline_lm_mean=base_lm,
            baseline_lm_std=base_std,
            internet_exposed=asset.internet_exposed or False,
            criticality=asset.criticality or "Medium",
        )
    else:
        # Portfolio scope: check IncidentAssumptionRecord or aggregate active assets/vulnerabilities
        assumptions = db.query(IncidentAssumptionRecord).filter(
            IncidentAssumptionRecord.is_current.is_(True)
        ).all()
        if assumptions:
            calc_lef = min(0.99, max(0.01, sum(a.event_frequency_per_year for a in assumptions) / len(assumptions)))
            calc_lm_mean = max(1000.0, sum(a.loss_magnitude_inr for a in assumptions) / len(assumptions))
            calc_lm_std = prev_assess.lm_std if prev_assess else 0.5
        elif prev_assess:
            calc_lef = prev_assess.lef
            calc_lm_mean = prev_assess.lm_mean
            calc_lm_std = prev_assess.lm_std
        else:
            calc_lef = 0.2
            calc_lm_mean = 200_000.0
            calc_lm_std = 0.5

    # 4. Execute Simulation with Error Isolation
    try:
        sim_res = run_monte_carlo(
            lef=calc_lef,
            lm_mean=calc_lm_mean,
            lm_std=calc_lm_std,
            seed=seed,
            iterations=10_000,
        )
    except Exception as exc:
        logger.error(f"Monte Carlo simulation failed during risk refresh: {exc}")
        # Log failure record, preserve previous assessment
        fail_rec = RiskRefreshRecord(
            refresh_id=refresh_id,
            assessment_id=prev_assess.id if prev_assess else None,
            asset_id=asset_id,
            scope=scope,
            trigger_reason=reason,
            status="failed",
            started_at=now,
            completed_at=datetime.now(timezone.utc),
            previous_eal=prev_metrics["eal"],
            previous_var_95=prev_metrics["var_95"],
            previous_cvar_95=prev_metrics["cvar_95"],
            details=json.dumps({"error": str(exc)}),
        )
        db.add(fail_rec)
        db.commit()
        raise RuntimeError(f"Risk refresh simulation failed: {str(exc)}")

    # 5. Evaluate Deltas
    upd_metrics = {
        "eal": sim_res["eal"],
        "var_95": sim_res["var_95"],
        "cvar_95": sim_res["cvar_95"],
    }
    deltas = evaluate_risk_change(prev_metrics, upd_metrics)

    # 6. Demote Previous Assessments from Latest Status
    if asset_id:
        db.query(Assessment).filter(Assessment.asset_id == asset_id).update({"is_latest": False})
    else:
        db.query(Assessment).filter(Assessment.asset_id.is_(None)).update({"is_latest": False})

    # 7. Persist New Assessment
    new_assessment = Assessment(
        lef=calc_lef,
        lm_mean=calc_lm_mean,
        lm_std=calc_lm_std,
        eal=sim_res["eal"],
        var_95=sim_res["var_95"],
        cvar_95=sim_res["cvar_95"],
        asset_id=asset_id,
        is_latest=True,
        trigger_reason=reason,
        refresh_id=refresh_id,
    )
    db.add(new_assessment)
    db.flush()

    # 8. Persist Refresh Execution Record
    completed_time = datetime.now(timezone.utc)
    refresh_rec = RiskRefreshRecord(
        refresh_id=refresh_id,
        assessment_id=new_assessment.id,
        asset_id=asset_id,
        scope=scope,
        trigger_reason=reason,
        status="success",
        started_at=now,
        completed_at=completed_time,
        previous_eal=prev_metrics["eal"],
        previous_var_95=prev_metrics["var_95"],
        previous_cvar_95=prev_metrics["cvar_95"],
        updated_eal=sim_res["eal"],
        updated_var_95=sim_res["var_95"],
        updated_cvar_95=sim_res["cvar_95"],
        details=json.dumps(deltas),
    )
    db.add(refresh_rec)
    db.commit()
    db.refresh(refresh_rec)
    db.refresh(new_assessment)

    return {
        "refresh_id": refresh_id,
        "status": "success",
        "scope": scope,
        "asset_id": asset_id,
        "trigger_reason": reason,
        "assessment": _serialize_assessment(new_assessment),
        "metrics_updated": {
            "eal": sim_res["eal"],
            "var_95": sim_res["var_95"],
            "cvar_95": sim_res["cvar_95"],
        },
        "changes": deltas,
        "executed_at": completed_time.isoformat(),
    }


def get_latest_assessment(db: Session, asset_id: str | None = None) -> dict[str, Any]:
    """Retrieve the latest valid risk assessment snapshot."""
    query = db.query(Assessment)
    if asset_id:
        assess = query.filter(Assessment.asset_id == asset_id, Assessment.is_latest.is_(True)).first()
        if not assess:
            assess = query.filter(Assessment.asset_id == asset_id).order_by(Assessment.timestamp.desc()).first()
    else:
        assess = query.filter(Assessment.asset_id.is_(None), Assessment.is_latest.is_(True)).first()
        if not assess:
            assess = query.order_by(Assessment.timestamp.desc()).first()

    if not assess:
        raise LookupError("No risk assessments found in database. Run an initial assessment or refresh.")

    return _serialize_assessment(assess)


def get_refresh_history(
    db: Session,
    limit: int = 50,
    scope: str | None = None,
    asset_id: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve chronologically ordered risk refresh execution records."""
    query = db.query(RiskRefreshRecord)
    if scope:
        query = query.filter(RiskRefreshRecord.scope == scope)
    if asset_id:
        query = query.filter(RiskRefreshRecord.asset_id == asset_id)

    records = query.order_by(RiskRefreshRecord.started_at.desc()).limit(limit).all()
    return [_serialize_refresh_record(r) for r in records]


def get_risk_trends(
    db: Session,
    asset_id: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Retrieve assessment snapshots over time for trend charting."""
    query = db.query(Assessment)
    if asset_id:
        query = query.filter(Assessment.asset_id == asset_id)
    else:
        query = query.filter(Assessment.asset_id.is_(None))

    records = query.order_by(Assessment.timestamp.desc()).limit(limit).all()
    # Return chronologically ascending
    return [_serialize_assessment(a) for a in reversed(records)]


def get_refresh_status(db: Session) -> dict[str, Any]:
    """Retrieve current risk refresh status, last execution, and latest metrics."""
    total_refreshes = db.query(RiskRefreshRecord).count()
    last_refresh = db.query(RiskRefreshRecord).order_by(RiskRefreshRecord.started_at.desc()).first()
    latest_assess = db.query(Assessment).order_by(Assessment.timestamp.desc()).first()

    return {
        "status": "ready",
        "total_refreshes": total_refreshes,
        "last_refresh": _serialize_refresh_record(last_refresh) if last_refresh else None,
        "latest_assessment": _serialize_assessment(latest_assess) if latest_assess else None,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
