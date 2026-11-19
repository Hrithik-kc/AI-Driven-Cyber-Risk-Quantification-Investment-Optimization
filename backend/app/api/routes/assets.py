"""Routes for Assets Management (FR-06).

Provides endpoints to list, inspect, create, update, and deactivate assets.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path as PathParam
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.services.asset_service import (
    list_assets,
    get_asset,
    create_asset,
    update_asset,
    delete_asset,
)

router = APIRouter(prefix="/api/assets", tags=["assets"])


class AssetCreateRequest(BaseModel):
    asset_id: str = Field(..., description="Unique asset identifier (e.g. SRV-DB-01)")
    asset_type: str = Field(..., description="Type of asset (Server, Database, Endpoint, Cloud)")
    criticality: str = Field("Medium", description="Criticality (Critical, High, Medium, Low)")
    asset_value_inr: float = Field(100000.0, ge=0.0, description="Financial asset replacement/loss value")
    internet_exposed: bool = Field(False, description="Whether asset is exposed to public Internet")
    owner: str | None = Field(None, description="Responsible business unit or owner")
    service_id: str | None = Field(None, description="Associated business service ID")
    source: str = Field("ManualEntry", description="Originating source")
    data_label: str = Field("user_provided", description="Data provenance label")


class AssetUpdateRequest(BaseModel):
    criticality: str | None = None
    asset_value_inr: float | None = Field(None, ge=0.0)
    internet_exposed: bool | None = None
    owner: str | None = None
    service_id: str | None = None
    is_current: bool | None = None


@router.get("")
def list_assets_endpoint(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
    asset_type: str | None = Query(None, description="Filter by asset type"),
    criticality: str | None = Query(None, description="Filter by criticality (Critical, High, Medium, Low)"),
    internet_exposed: bool | None = Query(None, description="Filter by Internet exposure"),
    service_id: str | None = Query(None, description="Filter by business service ID"),
    owner: str | None = Query(None, description="Filter by owner"),
    source: str | None = Query(None, description="Filter by source"),
    is_current: bool = Query(True, description="Filter by active status"),
    sort_by: str = Query("criticality", description="Sort field (criticality, asset_value_inr, asset_type, asset_id)"),
    sort_order: str = Query("desc", description="Sort order (asc, desc)"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve filterable, sortable, paginated assets (FR-06)."""
    return list_assets(
        db=db,
        page=page,
        page_size=page_size,
        asset_type=asset_type,
        criticality=criticality,
        internet_exposed=internet_exposed,
        service_id=service_id,
        owner=owner,
        source=source,
        is_current=is_current,
        sort_by=sort_by,
        sort_order=sort_order,
        tenant_id=tenant_id,
    )


@router.get("/{id}")
def get_asset_endpoint(
    id: str = PathParam(..., description="Asset identifier (e.g. AST-101)"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve detailed asset information with associated vulnerabilities."""
    try:
        return get_asset(db=db, asset_id=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.post("", status_code=201)
def create_asset_endpoint(
    req: AssetCreateRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Create a new asset with validation (FR-06)."""
    try:
        data = req.model_dump()
        data["tenant_id"] = tenant_id
        return create_asset(db=db, data=data)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.put("/{id}")
def update_asset_endpoint(
    req: AssetUpdateRequest,
    id: str = PathParam(..., description="Asset identifier"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Update asset fields."""
    try:
        return update_asset(db=db, asset_id=id, updates=req.model_dump(exclude_unset=True), tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.delete("/{id}")
def delete_asset_endpoint(
    id: str = PathParam(..., description="Asset identifier"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Deactivate an asset (FR-06)."""
    try:
        return delete_asset(db=db, asset_id=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
