"""Routes for reports and exports (FR-18).

Thin HTTP layer only: parse -> call service -> return response.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.models import Assessment, AssetRecord, VulnerabilityRecord
from backend.app.services.report_service import (
    generate_comprehensive_csv,
    generate_analysis_pdf,
    generate_risk_assessment_csv,
)

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])


class ExportPayload(BaseModel):
    title: str = Field(
        default="Cyber Risk Quantification & Optimization Report",
        description="Report document title",
    )
    budget: float | None = Field(
        default=None,
        description="Optional security budget override for portfolio optimization section",
    )
    assessment: dict[str, Any] | None = Field(
        default=None,
        description="Quantitative risk assessment results dictionary",
    )
    optimization: dict[str, Any] | None = Field(
        default=None,
        description="Security investment optimization results dictionary",
    )


def _resolve_report_data(
    payload: ExportPayload,
    db: Session,
    tenant_id: str = "default",
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    """Resolve assessment, optimization, and inventory telemetry data, connecting to exact DB records."""
    assessment_data = payload.assessment
    optimization_data = payload.optimization

    # 1. Resolve Assessment Data from DB if not passed
    if not assessment_data:
        ass_q = db.query(Assessment)
        if tenant_id:
            ass_q = ass_q.filter(Assessment.tenant_id == tenant_id)
        latest = ass_q.order_by(Assessment.id.desc()).first()
        if not latest:
            # Fallback across tenants if not isolated
            latest = db.query(Assessment).order_by(Assessment.id.desc()).first()

        if latest:
            assessment_data = {
                "id": latest.id,
                "timestamp": latest.timestamp.isoformat() if latest.timestamp else "",
                "lef": latest.lef,
                "lm_mean": latest.lm_mean,
                "lm_std": latest.lm_std,
                "eal": latest.eal,
                "var_95": latest.var_95,
                "cvar_95": latest.cvar_95,
                "data_label": "observed_historical",
            }

    # 2. Resolve Optimization Data dynamically based on current baseline EAL and user budget
    if not optimization_data and assessment_data is not None:
        try:
            from backend.app.services.optimization_service import run_portfolio_optimization
            baseline_eal = float(assessment_data.get("eal", 0.0)) or None
            # Default to realistic enterprise budget (e.g. ₹20,00,000) or user-specified budget
            opt_budget = float(payload.budget) if payload.budget is not None else 2000000.0
            optimization_data = run_portfolio_optimization(
                db=db,
                budget=opt_budget,
                baseline_eal=baseline_eal,
            )
            # Ensure budget field is explicitly recorded
            if optimization_data and "budget" not in optimization_data:
                optimization_data["budget"] = opt_budget
        except Exception:
            pass

    # 3. Resolve Real Organizational Telemetry / Inventory Summary
    inventory_summary: dict[str, Any] | None = None
    try:
        asset_count = db.query(AssetRecord).filter(AssetRecord.is_current == True).count()  # noqa: E712
        crit_asset_count = (
            db.query(AssetRecord)
            .filter(AssetRecord.is_current == True, AssetRecord.criticality.ilike("critical"))  # noqa: E712
            .count()
        )
        vuln_count = (
            db.query(VulnerabilityRecord)
            .filter(VulnerabilityRecord.is_current == True)  # noqa: E712
            .count()
        )
        kev_count = (
            db.query(VulnerabilityRecord)
            .filter(VulnerabilityRecord.is_current == True, VulnerabilityRecord.known_exploited == True)  # noqa: E712
            .count()
        )
        inventory_summary = {
            "total_assets": asset_count,
            "critical_assets": crit_asset_count,
            "total_vulnerabilities": vuln_count,
            "known_exploited_vulnerabilities": kev_count,
        }
    except Exception:
        pass

    return assessment_data, optimization_data, inventory_summary


@router.post("/export/csv")
def export_csv(
    payload: ExportPayload,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> Response:
    """Generate and download a CSV report for risk assessment and control optimization."""
    assessment_data, optimization_data, inventory_summary = _resolve_report_data(payload, db, tenant_id=tenant_id)
    csv_content = generate_comprehensive_csv(
        assessment_data=assessment_data,
        optimization_data=optimization_data,
        inventory_summary=inventory_summary,
    )

    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="report.generated",
            payload={"format": "csv", "title": payload.title},
            tenant_id=tenant_id,
        )
    except Exception:
        pass

    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="cyber_risk_report.csv"'},
    )


@router.post("/export/pdf")
def export_pdf(
    payload: ExportPayload,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> Response:
    """Generate and download an executive PDF report for risk analysis and optimization."""
    assessment_data, optimization_data, inventory_summary = _resolve_report_data(payload, db, tenant_id=tenant_id)
    pdf_bytes = generate_analysis_pdf(
        assessment_data=assessment_data,
        optimization_data=optimization_data,
        inventory_summary=inventory_summary,
        title=payload.title,
    )

    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="report.generated",
            payload={"format": "pdf", "title": payload.title},
            tenant_id=tenant_id,
        )
    except Exception:
        pass

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="cyber_risk_report.pdf"'},
    )


@router.get("/export/assessment/{assessment_id}/csv")
def export_assessment_csv(
    assessment_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Export a historical assessment by database ID as a CSV."""
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(status_code=404, detail=f"Assessment ID {assessment_id} not found")

    data = {
        "id": assessment.id,
        "timestamp": assessment.timestamp.isoformat(),
        "lef": assessment.lef,
        "lm_mean": assessment.lm_mean,
        "lm_std": assessment.lm_std,
        "eal": assessment.eal,
        "var_95": assessment.var_95,
        "cvar_95": assessment.cvar_95,
        "data_label": "observed_historical",
    }
    csv_content = generate_risk_assessment_csv(data)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="assessment_{assessment_id}.csv"'},
    )


@router.get("/export/assessment/{assessment_id}/pdf")
def export_assessment_pdf(
    assessment_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Export a historical assessment by database ID as an executive PDF report."""
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(status_code=404, detail=f"Assessment ID {assessment_id} not found")

    data = {
        "id": assessment.id,
        "timestamp": assessment.timestamp.isoformat(),
        "lef": assessment.lef,
        "lm_mean": assessment.lm_mean,
        "lm_std": assessment.lm_std,
        "eal": assessment.eal,
        "var_95": assessment.var_95,
        "cvar_95": assessment.cvar_95,
        "data_label": "observed_historical",
    }
    pdf_bytes = generate_analysis_pdf(
        assessment_data=data,
        title=f"Assessment #{assessment_id} Risk Report",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="assessment_{assessment_id}.pdf"'},
    )
