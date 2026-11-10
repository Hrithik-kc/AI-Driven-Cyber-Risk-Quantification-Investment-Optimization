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
from backend.app.models import Assessment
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
    assessment: dict[str, Any] | None = Field(
        default=None,
        description="Quantitative risk assessment results dictionary",
    )
    optimization: dict[str, Any] | None = Field(
        default=None,
        description="Security investment optimization results dictionary",
    )


@router.post("/export/csv")
def export_csv(
    payload: ExportPayload,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> Response:
    """Generate and download a CSV report for risk assessment and control optimization."""
    csv_content = generate_comprehensive_csv(
        assessment_data=payload.assessment,
        optimization_data=payload.optimization,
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
    pdf_bytes = generate_analysis_pdf(
        assessment_data=payload.assessment,
        optimization_data=payload.optimization,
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
