"""Scenario Builder Service (FR-12).

Orchestrates scenario definition, control selection resolution, parameter overrides,
risk delta calculation, and persistence of what-if scenarios in the database.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import ScenarioRecord, Assessment, Control
from backend.app.engine.scenario_engine import evaluate_scenario_risk


def _serialize_scenario(rec: ScenarioRecord) -> dict[str, Any]:
    sim_res = None
    if rec.simulation_results:
        try:
            sim_res = json.loads(rec.simulation_results)
        except Exception:
            sim_res = None

    ctrl_en = []
    if rec.control_ids_enabled:
        try:
            ctrl_en = json.loads(rec.control_ids_enabled)
        except Exception:
            ctrl_en = []

    ctrl_dis = []
    if rec.control_ids_disabled:
        try:
            ctrl_dis = json.loads(rec.control_ids_disabled)
        except Exception:
            ctrl_dis = []

    overrides = {}
    if rec.parameter_overrides:
        try:
            overrides = json.loads(rec.parameter_overrides)
        except Exception:
            overrides = {}

    return {
        "id": rec.id,
        "scenario_id": rec.scenario_id,
        "name": rec.name,
        "description": rec.description,
        "baseline_assessment_id": rec.baseline_assessment_id,
        "control_ids_enabled": ctrl_en,
        "control_ids_disabled": ctrl_dis,
        "parameter_overrides": overrides,
        "simulation_results": sim_res,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def simulate_scenario(db: Session, data: dict[str, Any], tenant_id: str | None = None) -> dict[str, Any]:
    """Execute what-if risk simulation for selected controls and parameter overrides (FR-12)."""
    active_tenant = tenant_id or str(data.get("tenant_id") or "default").strip()

    # 1. Determine baseline parameters
    assessment_id = data.get("baseline_assessment_id")
    baseline: Assessment | None = None
    if assessment_id is not None:
        q_ass = db.query(Assessment).filter(Assessment.id == assessment_id)
        if active_tenant:
            q_ass = q_ass.filter(Assessment.tenant_id == active_tenant)
        baseline = q_ass.first()
    else:
        q_ass = db.query(Assessment)
        if active_tenant:
            q_ass = q_ass.filter(Assessment.tenant_id == active_tenant)
        baseline = q_ass.order_by(Assessment.timestamp.desc()).first()

    baseline_lef = float(data.get("lef") or data.get("baseline_lef") or (baseline.lef if baseline else 0.25))
    baseline_lm_mean = float(data.get("lm_mean") or data.get("baseline_lm_mean") or (baseline.lm_mean if baseline else 150_000.0))
    baseline_lm_std = float(data.get("lm_std") or data.get("baseline_lm_std") or (baseline.lm_std if baseline else 0.5))

    # 2. Resolve controls
    ctrl_q = db.query(Control)
    if active_tenant:
        ctrl_q = ctrl_q.filter(Control.tenant_id == active_tenant)
    all_controls = ctrl_q.all() or db.query(Control).all()
    controls_map = {str(c.id): c for c in all_controls}

    raw_enabled = data.get("control_ids_enabled") or data.get("selected_control_ids") or []
    enabled_ids = {str(cid) for cid in raw_enabled}
    disabled_ids = {str(cid) for cid in data.get("control_ids_disabled", [])}

    # If explicit controls provided in request, combine with DB controls
    selected_controls = []
    if "controls" in data and isinstance(data["controls"], list):
        for c in data["controls"]:
            selected_controls.append({
                "id": c.get("id"),
                "name": c.get("name", "Custom Control"),
                "cost": float(c.get("cost", 0.0)),
                "effectiveness": float(c.get("effectiveness", 0.0)),
                "target_parameter": c.get("target_parameter", "frequency"),
            })
    else:
        # Default: all controls enabled except explicitly disabled ones
        for cid, c in controls_map.items():
            if enabled_ids and cid not in enabled_ids:
                continue
            if cid in disabled_ids:
                continue
            selected_controls.append({
                "id": c.id,
                "name": c.name,
                "cost": c.cost,
                "effectiveness": c.effectiveness,
                "target_parameter": "frequency",
            })

    overrides = data.get("parameter_overrides") or {}
    budget = data.get("budget")
    iterations = int(data.get("iterations", 10_000))
    seed = int(data.get("seed", 42))

    eval_result = evaluate_scenario_risk(
        baseline_lef=baseline_lef,
        baseline_lm_mean=baseline_lm_mean,
        baseline_lm_std=baseline_lm_std,
        selected_controls=selected_controls,
        parameter_overrides=overrides,
        budget=budget,
        iterations=iterations,
        seed=seed,
    )

    eval_result["scenario_name"] = data.get("scenario_name", "Untitled Scenario")
    eval_result["baseline_assessment_id"] = baseline.id if baseline else None
    return eval_result


def save_scenario(db: Session, data: dict[str, Any], tenant_id: str | None = None) -> dict[str, Any]:
    """Simulate and persist a saved what-if scenario (FR-12)."""
    active_tenant = tenant_id or str(data.get("tenant_id") or "default").strip()
    scenario_id = data.get("scenario_id") or f"SCN-{uuid.uuid4().hex[:8].upper()}"
    name = str(data.get("name") or data.get("scenario_name", "Custom What-If Scenario"))
    description = data.get("description")

    # Run simulation to ensure results are captured
    sim_results = simulate_scenario(db, data, tenant_id=active_tenant)

    enabled = data.get("control_ids_enabled", [])
    disabled = data.get("control_ids_disabled", [])
    overrides = data.get("parameter_overrides", {})

    rec = db.query(ScenarioRecord).filter(
        ScenarioRecord.scenario_id == scenario_id,
        ScenarioRecord.tenant_id == active_tenant,
    ).first()
    now = datetime.now(timezone.utc)
    if rec:
        rec.name = name
        rec.description = description
        rec.control_ids_enabled = json.dumps(enabled)
        rec.control_ids_disabled = json.dumps(disabled)
        rec.parameter_overrides = json.dumps(overrides)
        rec.simulation_results = json.dumps(sim_results)
        rec.updated_at = now
    else:
        rec = ScenarioRecord(
            tenant_id=active_tenant,
            scenario_id=scenario_id,
            name=name,
            description=description,
            baseline_assessment_id=sim_results.get("baseline_assessment_id"),
            control_ids_enabled=json.dumps(enabled),
            control_ids_disabled=json.dumps(disabled),
            parameter_overrides=json.dumps(overrides),
            simulation_results=json.dumps(sim_results),
            created_at=now,
            updated_at=now,
        )
        db.add(rec)

    db.commit()
    db.refresh(rec)

    # Emit webhook event
    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="scenario.completed",
            payload={
                "scenario_id": rec.scenario_id,
                "name": rec.name,
                "simulated_eal": sim_results.get("simulated_metrics", {}).get("simulated_eal"),
                "delta_eal": sim_results.get("simulated_metrics", {}).get("delta_eal"),
            },
            tenant_id=active_tenant,
        )
    except Exception:
        pass

    return _serialize_scenario(rec)


def list_saved_scenarios(db: Session, tenant_id: str | None = None) -> list[dict[str, Any]]:
    """List all saved what-if scenario records for the specified tenant."""
    q = db.query(ScenarioRecord)
    if tenant_id:
        q = q.filter(ScenarioRecord.tenant_id == tenant_id)
    records = q.order_by(ScenarioRecord.created_at.desc()).all()
    return [_serialize_scenario(r) for r in records]


def get_saved_scenario(db: Session, identifier: str | int, tenant_id: str | None = None) -> dict[str, Any]:
    """Retrieve saved scenario by id or scenario_id."""
    q = db.query(ScenarioRecord)
    if tenant_id:
        q = q.filter(ScenarioRecord.tenant_id == tenant_id)

    rec = None
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        rec = q.filter(ScenarioRecord.id == int(identifier)).first()
    if not rec:
        rec = q.filter(ScenarioRecord.scenario_id == str(identifier)).first()

    if not rec:
        raise LookupError(f"Scenario '{identifier}' not found.")
    return _serialize_scenario(rec)


def delete_saved_scenario(db: Session, identifier: str | int, tenant_id: str | None = None) -> dict[str, Any]:
    """Delete a saved scenario."""
    q = db.query(ScenarioRecord)
    if tenant_id:
        q = q.filter(ScenarioRecord.tenant_id == tenant_id)

    rec = None
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        rec = q.filter(ScenarioRecord.id == int(identifier)).first()
    if not rec:
        rec = q.filter(ScenarioRecord.scenario_id == str(identifier)).first()

    if not rec:
        raise LookupError(f"Scenario '{identifier}' not found.")

    sid = rec.scenario_id
    db.delete(rec)
    db.commit()
    return {"status": "deleted", "scenario_id": sid}
