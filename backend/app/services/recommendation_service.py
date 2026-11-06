"""
Remediation Recommendations Service (FR-28, Section 5.9).

Orchestrates database queries (vulnerabilities, assets, controls, assessments),
calls pure engine calculations in backend/app/engine/prioritization.py,
integrates with the optimization engine, and manages recommendation lifecycles.
"""

from __future__ import annotations

import logging
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    VulnerabilityRecord,
    AssetRecord,
    Control,
    Assessment,
    RecommendationRecord,
)
from backend.app.engine.prioritization import (
    generate_vulnerability_remediations,
    rank_control_recommendations,
)
from backend.app.engine.math_engine import optimize_investments

logger = logging.getLogger(__name__)

VALID_STATUSES = {"recommended", "in_progress", "completed", "accepted_risk"}


def generate_and_save_recommendations(
    db: Session,
    budget: float | None = None,
    assessment_id: int | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Generate prioritized actionable remediation recommendations from available data.

    Combines:
    1. Vulnerability finding prioritizations (CVSS, KEV, asset exposure, criticality).
    2. Candidate security control investments (ranked by EAL reduction & budget optimization).
    """
    # 1. Fetch assets
    assets = db.query(AssetRecord).filter(AssetRecord.is_current.is_(True)).all()
    assets_map = {
        a.asset_id: {
            "asset_id": a.asset_id,
            "criticality": a.criticality,
            "internet_exposed": a.internet_exposed,
            "service_id": a.service_id,
            "asset_value_inr": a.asset_value_inr,
        }
        for a in assets
    }

    # 2. Fetch open vulnerabilities
    vulns = (
        db.query(VulnerabilityRecord)
        .filter(
            VulnerabilityRecord.is_current.is_(True),
            VulnerabilityRecord.status.notin_(["resolved", "mitigated", "closed"]),
        )
        .all()
    )
    vuln_dicts = [
        {
            "cve_id": v.cve_id,
            "asset_id": v.asset_id,
            "cvss_score": v.cvss_score,
            "known_exploited": v.known_exploited,
            "status": v.status,
        }
        for v in vulns
    ]

    # Generate vulnerability remediations
    vuln_recs = generate_vulnerability_remediations(vuln_dicts, assets_map)

    # 3. Fetch latest assessment & controls for control recommendations
    if assessment_id:
        assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    else:
        assessment = db.query(Assessment).order_by(Assessment.id.desc()).first()

    baseline_eal = assessment.eal if assessment else 100000.0

    controls = db.query(Control).all()
    control_dicts = [
        {
            "id": c.id,
            "name": c.name,
            "cost": c.cost,
            "effectiveness": c.effectiveness,
        }
        for c in controls
    ]

    control_recs = rank_control_recommendations(
        candidate_controls=control_dicts,
        baseline_eal=baseline_eal,
        budget=budget,
    )

    # If a budget is provided, run optimizer to identify optimal portfolio
    optimizer_result = None
    if budget is not None and budget >= 0 and control_dicts:
        try:
            optimizer_result = optimize_investments(
                baseline_eal=baseline_eal,
                controls=control_dicts,
                budget=budget,
                baseline_var=assessment.var_95 if assessment else None,
                baseline_cvar=assessment.cvar_95 if assessment else None,
            )
            # Mark optimizer-selected controls
            selected_ids = {str(sc["id"]) for sc in optimizer_result.get("selected_controls", [])}
            for cr in control_recs:
                cr["optimizer_selected"] = cr["target_control_id"] in selected_ids
        except Exception as e:
            logger.warning("Optimization failed during recommendation generation: %s", e)

    all_recs = vuln_recs + control_recs

    # Optional DB persistence
    if persist:
        for r in all_recs:
            rec_id = r["recommendation_id"]
            existing = db.query(RecommendationRecord).filter(RecommendationRecord.recommendation_id == rec_id).first()
            if not existing:
                db.add(
                    RecommendationRecord(
                        recommendation_id=rec_id,
                        title=r["title"],
                        description=r["description"],
                        action_type=r["action_type"],
                        priority=r["priority"],
                        priority_score=r.get("priority_score", 0.0),
                        target_cve_id=r.get("target_cve_id"),
                        target_asset_id=r.get("target_asset_id"),
                        target_service_id=r.get("target_service_id"),
                        target_control_id=r.get("target_control_id"),
                        estimated_cost=r.get("estimated_cost", 0.0),
                        estimated_risk_reduction=r.get("estimated_risk_reduction", 0.0),
                        execution_status="recommended",
                        rationale=r["rationale"],
                        assessment_id=assessment.id if assessment else None,
                    )
                )
        db.commit()

    # Summary metrics
    critical_count = sum(1 for r in all_recs if r["priority"] == "Critical")
    high_count = sum(1 for r in all_recs if r["priority"] == "High")
    medium_count = sum(1 for r in all_recs if r["priority"] == "Medium")
    low_count = sum(1 for r in all_recs if r["priority"] == "Low")

    return {
        "total_recommendations": len(all_recs),
        "vulnerability_remediations_count": len(vuln_recs),
        "control_recommendations_count": len(control_recs),
        "priority_summary": {
            "Critical": critical_count,
            "High": high_count,
            "Medium": medium_count,
            "Low": low_count,
        },
        "recommendations": all_recs,
        "optimizer_solution": optimizer_result,
        "disclaimer": (
            "Recommendations are automated decision-support outputs based on current risk "
            "assumptions and available telemetry. Action execution requires qualified administrative review."
        ),
    }


def list_recommendations(
    db: Session,
    status: str | None = None,
    priority: str | None = None,
    action_type: str | None = None,
    asset_id: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve stored remediation recommendations with optional filters."""
    query = db.query(RecommendationRecord)

    if status:
        query = query.filter(RecommendationRecord.execution_status == status.lower())
    if priority:
        query = query.filter(RecommendationRecord.priority == priority.capitalize())
    if action_type:
        query = query.filter(RecommendationRecord.action_type == action_type.lower())
    if asset_id:
        query = query.filter(RecommendationRecord.target_asset_id == asset_id)

    records = query.order_by(RecommendationRecord.priority_score.desc(), RecommendationRecord.id.desc()).all()
    return [
        {
            "id": r.id,
            "recommendation_id": r.recommendation_id,
            "title": r.title,
            "description": r.description,
            "action_type": r.action_type,
            "priority": r.priority,
            "priority_score": r.priority_score,
            "target_cve_id": r.target_cve_id,
            "target_asset_id": r.target_asset_id,
            "target_service_id": r.target_service_id,
            "target_control_id": r.target_control_id,
            "estimated_cost": r.estimated_cost,
            "estimated_risk_reduction": r.estimated_risk_reduction,
            "execution_status": r.execution_status,
            "rationale": r.rationale,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "assessment_id": r.assessment_id,
        }
        for r in records
    ]


def update_recommendation_status(
    db: Session,
    recommendation_id: str | int,
    new_status: str,
) -> dict[str, Any]:
    """Update the execution status of a recommendation."""
    status_clean = new_status.strip().lower()
    if status_clean not in VALID_STATUSES:
        raise ValueError(
            f"Invalid status '{new_status}'. Allowed values are: {', '.join(sorted(VALID_STATUSES))}"
        )

    if isinstance(recommendation_id, int) or str(recommendation_id).isdigit():
        rec = db.query(RecommendationRecord).filter(
            (RecommendationRecord.id == int(recommendation_id)) |
            (RecommendationRecord.recommendation_id == str(recommendation_id))
        ).first()
    else:
        rec = db.query(RecommendationRecord).filter(
            RecommendationRecord.recommendation_id == str(recommendation_id)
        ).first()

    if not rec:
        raise LookupError(f"Recommendation with ID '{recommendation_id}' not found.")

    rec.execution_status = status_clean
    db.commit()

    return {
        "recommendation_id": rec.recommendation_id,
        "title": rec.title,
        "new_status": rec.execution_status,
        "message": f"Recommendation status successfully updated to '{status_clean}'.",
    }
