"""Routes for Vulnerabilities Management (FR-05).

Provides endpoints to list, filter, inspect, create, update, and deactivate
vulnerability findings.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path as PathParam
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.services.vulnerability_service import (
    list_vulnerabilities,
    get_vulnerability,
    create_vulnerability,
    update_vulnerability,
    delete_vulnerability,
)

router = APIRouter(prefix="/api/vulnerabilities", tags=["vulnerabilities"])


class VulnerabilityCreateRequest(BaseModel):
    cve_id: str = Field(..., description="CVE identifier (e.g. CVE-2024-21413)")
    asset_id: str = Field(..., description="Target affected asset ID")
    cvss_score: float | None = Field(None, ge=0.0, le=10.0, description="CVSS v3 base score (0.0 to 10.0)")
    known_exploited: bool = Field(False, description="True if vulnerability is in CISA KEV catalog")
    status: str = Field("open", description="Vulnerability status (open, in_progress, resolved)")
    source: str = Field("ManualEntry", description="Originating security source")
    data_label: str = Field("user_provided", description="Data provenance label")


class VulnerabilityUpdateRequest(BaseModel):
    cvss_score: float | None = Field(None, ge=0.0, le=10.0)
    known_exploited: bool | None = None
    status: str | None = None
    is_current: bool | None = None


@router.get("")
def list_vulnerabilities_endpoint(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    cve_id: str | None = Query(None, description="Search by CVE ID substring"),
    asset_id: str | None = Query(None, description="Filter by target asset ID"),
    cvss_min: float | None = Query(None, ge=0.0, le=10.0, description="Minimum CVSS score"),
    cvss_max: float | None = Query(None, ge=0.0, le=10.0, description="Maximum CVSS score"),
    known_exploited: bool | None = Query(None, description="Filter by CISA KEV status"),
    status: str | None = Query(None, description="Filter by status (open, in_progress, resolved)"),
    source: str | None = Query(None, description="Filter by scanner / source"),
    severity: str | None = Query(None, description="Filter by severity (critical, high, medium, low)"),
    is_current: bool = Query(True, description="Filter by current active status"),
    sort_by: str = Query("cvss_score", description="Sort field (cvss_score, cve_id, source_date, asset_id)"),
    sort_order: str = Query("desc", description="Sort order (asc, desc)"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve filterable, sortable, paginated vulnerability findings (FR-05)."""
    return list_vulnerabilities(
        db=db,
        page=page,
        page_size=page_size,
        cve_id=cve_id,
        asset_id=asset_id,
        cvss_min=cvss_min,
        cvss_max=cvss_max,
        known_exploited=known_exploited,
        status=status,
        source=source,
        severity=severity,
        is_current=is_current,
        sort_by=sort_by,
        sort_order=sort_order,
        tenant_id=tenant_id,
    )


@router.get("/{id}")
def get_vulnerability_endpoint(
    id: str = PathParam(..., description="Vulnerability record ID or CVE ID"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve details for a single vulnerability finding."""
    try:
        return get_vulnerability(db=db, identifier=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.post("", status_code=201)
def create_vulnerability_endpoint(
    req: VulnerabilityCreateRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Register a new vulnerability finding with validation (FR-05)."""
    try:
        return create_vulnerability(db=db, data=req.model_dump(), tenant_id=tenant_id)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.put("/{id}")
def update_vulnerability_endpoint(
    req: VulnerabilityUpdateRequest,
    id: str = PathParam(..., description="Vulnerability record ID or CVE ID"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Update fields on an existing vulnerability finding."""
    try:
        return update_vulnerability(
            db=db,
            identifier=id,
            updates=req.model_dump(exclude_unset=True),
            tenant_id=tenant_id,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.delete("/{id}")
def delete_vulnerability_endpoint(
    id: str = PathParam(..., description="Vulnerability record ID or CVE ID"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Deactivate vulnerability finding."""
    try:
        return delete_vulnerability(db=db, identifier=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
