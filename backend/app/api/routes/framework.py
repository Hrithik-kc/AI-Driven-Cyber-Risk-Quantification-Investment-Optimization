"""
Routes for NIST CSF 2.0 Governance and Framework Mapping (FR-31).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.api.deps import get_current_tenant
from backend.app.services.governance_service import (
    get_framework_taxonomy,
    list_framework_mappings,
    create_or_update_mapping,
    get_governance_coverage,
    get_governance_gaps,
    get_governance_summary,
    sync_tenant_framework,
)

router = APIRouter(prefix="/api/framework", tags=["governance-framework"])


class CreateMappingRequest(BaseModel):
    mapping_id: str | None = Field(None, description="Unique mapping identifier (e.g. MAP-001)")
    framework_control_or_outcome: str = Field(..., description="NIST CSF 2.0 identifier (e.g. PR.AA-03, PR.PS-02, DE.CM)")
    control_id: str = Field(..., description="Security control identifier (e.g. CTRL-MFA, CTRL-EDR)")
    evidence_ref: str | None = Field(None, description="Audit evidence reference / artifact link")
    mapping_rationale: str | None = Field(None, description="Explicit technical rationale for the mapping")
    review_status: str = Field("mapped", description="mapped | unmapped | evidence_missing | review_required")
    implementation_status: str = Field("implemented", description="implemented | in_progress | planned | not_implemented")
    source: str = Field("UserAssessment", description="Source or author of the mapping")


@router.get("/nist-csf-2")
def get_taxonomy_endpoint():
    """Retrieve the official NIST CSF 2.0 reference taxonomy (Functions, Categories, Subcategories)."""
    try:
        return get_framework_taxonomy()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load taxonomy: {str(e)}")


@router.get("/mappings")
def list_mappings_endpoint(
    function_id: str | None = Query(None, description="Filter by Function ID (GV, ID, PR, DE, RS, RC)"),
    category_id: str | None = Query(None, description="Filter by Category ID (e.g. PR.AA)"),
    review_status: str | None = Query(None, description="Filter by review status"),
    implementation_status: str | None = Query(None, description="Filter by implementation status"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve security control mappings to NIST CSF 2.0 outcomes."""
    mappings = list_framework_mappings(
        db=db,
        function_id=function_id,
        category_id=category_id,
        review_status=review_status,
        implementation_status=implementation_status,
        tenant_id=tenant_id,
    )
    return {"total": len(mappings), "mappings": mappings}


@router.post("/mappings")
def create_mapping_endpoint(
    req: CreateMappingRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Create or update a control mapping to a NIST CSF 2.0 outcome."""
    try:
        res = create_or_update_mapping(
            db=db,
            mapping_data=req.model_dump(),
            tenant_id=tenant_id,
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to persist mapping: {str(e)}")


@router.get("/coverage")
def get_coverage_endpoint(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Calculate governance coverage rates across NIST CSF 2.0 Functions and Categories."""
    try:
        return get_governance_coverage(db, tenant_id=tenant_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate coverage: {str(e)}")


@router.get("/gaps")
def get_gaps_endpoint(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Identify governance gaps, unmapped controls, and missing evidence items linked to risk."""
    try:
        return get_governance_gaps(db, tenant_id=tenant_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate governance gaps: {str(e)}")


@router.get("/summary")
def get_summary_endpoint(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve unified executive governance report for NIST CSF 2.0."""
    try:
        return get_governance_summary(db, tenant_id=tenant_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to compile governance summary: {str(e)}")


@router.post("/sync")
def sync_framework_endpoint(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Synchronize standard reference controls and NIST CSF 2.0 mappings for the tenant."""
    try:
        return sync_tenant_framework(db, tenant_id=tenant_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync framework: {str(e)}")
