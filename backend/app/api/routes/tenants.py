"""Tenant administration API routes (FR-35 Multi-Tenancy).

Allows administrators to provision, inspect, update, and manage tenant organizations
and manage user-tenant memberships.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_db, require_permission, require_role
from backend.app.core.rbac import PermissionEnum, RoleEnum
from backend.app.models import TenantRecord, UserRecord
from backend.app.services import tenant_service

router = APIRouter(prefix="/api/v1/tenants", tags=["tenants"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class CreateTenantRequest(BaseModel):
    name: str = Field(..., min_length=2, description="Tenant organization name")
    slug: str = Field(..., min_length=2, description="Unique URL-safe identifier")
    tier: str = Field(default="standard", description="Subscription tier: standard | enterprise")
    settings: dict[str, Any] | None = Field(default=None, description="Optional custom configurations")


class UpdateTenantRequest(BaseModel):
    name: str | None = None
    status: str | None = None
    tier: str | None = None
    settings: dict[str, Any] | None = None


class AddTenantUserRequest(BaseModel):
    user_id: str = Field(..., description="Target user identifier")
    tenant_role: str = Field(default=RoleEnum.VIEWER.value, description="Role within tenant")


class TenantOut(BaseModel):
    tenant_id: str
    name: str
    slug: str
    status: str
    tier: str
    settings: dict[str, Any]
    created_at: str

    model_config = {"from_attributes": True}


class TenantListResponse(BaseModel):
    total: int
    tenants: list[TenantOut]


def _format_tenant(t: TenantRecord) -> TenantOut:
    settings = {}
    if t.settings:
        try:
            settings = json.loads(t.settings)
        except Exception:
            settings = {}
    return TenantOut(
        tenant_id=t.tenant_id,
        name=t.name,
        slug=t.slug,
        status=t.status,
        tier=t.tier,
        settings=settings,
        created_at=t.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=TenantListResponse)
def list_tenants(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: str | None = None,
    tier: str | None = None,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_READ)),
    db: Session = Depends(get_db),
):
    """List tenant organizations with pagination."""
    items, total = tenant_service.list_tenants(db, skip=skip, limit=limit, status=status, tier=tier)
    return TenantListResponse(total=total, tenants=[_format_tenant(t) for t in items])


@router.post("", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
def create_tenant(
    req: CreateTenantRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Provision a new tenant organization."""
    try:
        tenant = tenant_service.create_tenant(
            db,
            name=req.name,
            slug=req.slug,
            tier=req.tier,
            settings=req.settings,
        )
        return _format_tenant(tenant)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{tenant_id}", response_model=TenantOut)
def get_tenant(
    tenant_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_READ)),
    db: Session = Depends(get_db),
):
    """Retrieve details for a specific tenant organization."""
    tenant = tenant_service.get_tenant(db, tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Tenant '{tenant_id}' not found.")
    return _format_tenant(tenant)


@router.put("/{tenant_id}", response_model=TenantOut)
def update_tenant(
    tenant_id: str,
    req: UpdateTenantRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Update tenant metadata, status, or configuration."""
    try:
        tenant = tenant_service.update_tenant(
            db,
            tenant_id,
            name=req.name,
            status=req.status,
            tier=req.tier,
            settings=req.settings,
        )
        return _format_tenant(tenant)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{tenant_id}")
def delete_tenant(
    tenant_id: str,
    hard_delete: bool = Query(False, description="Whether to permanently remove record"),
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Archive or remove a tenant organization."""
    if tenant_id in ("default", "TNT-DEFAULT"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete or archive default system tenant.",
        )
    success = tenant_service.delete_or_archive_tenant(db, tenant_id, hard_delete=hard_delete)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Tenant '{tenant_id}' not found.")
    return {"status": "success", "detail": f"Tenant '{tenant_id}' has been archived."}


@router.post("/{tenant_id}/users")
def add_user_to_tenant(
    tenant_id: str,
    req: AddTenantUserRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Associate a user with a tenant organization."""
    try:
        membership = tenant_service.add_user_to_tenant(
            db,
            tenant_id=tenant_id,
            user_id=req.user_id,
            tenant_role=req.tenant_role,
        )
        return {
            "status": "success",
            "membership_id": membership.membership_id,
            "tenant_id": membership.tenant_id,
            "user_id": membership.user_id,
            "tenant_role": membership.tenant_role,
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{tenant_id}/users/{user_id}")
def remove_user_from_tenant(
    tenant_id: str,
    user_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Remove user membership from a tenant."""
    success = tenant_service.remove_user_from_tenant(db, tenant_id=tenant_id, user_id=user_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant membership not found.")
    return {"status": "success", "detail": f"User '{user_id}' removed from tenant '{tenant_id}'."}


@router.get("/{tenant_id}/users")
def list_tenant_users(
    tenant_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.TENANTS_READ)),
    db: Session = Depends(get_db),
):
    """List all authorized members of a tenant."""
    users = tenant_service.get_tenant_users(db, tenant_id=tenant_id)
    return {"tenant_id": tenant_id, "members": users}

