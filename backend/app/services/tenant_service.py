"""Tenant management service for multi-tenancy isolation (FR-35).

Manages tenant lifecycles, tenant membership mapping, user authorization across tenants,
and tenant-scoped filtering helpers.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.core.rbac import RoleEnum
from backend.app.models import (
    TenantMembershipRecord,
    TenantRecord,
    UserRecord,
)

SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_slug(slug: str) -> str:
    """Validate URL-safe slug."""
    if not slug or not isinstance(slug, str):
        raise ValueError("Tenant slug cannot be empty.")
    slug = slug.strip().lower()
    if not SLUG_REGEX.match(slug):
        raise ValueError(f"Invalid tenant slug '{slug}'. Must be lowercase alphanumeric and hyphens only.")
    return slug


def create_tenant(
    db: Session,
    *,
    name: str,
    slug: str,
    tier: str = "standard",
    settings: dict[str, Any] | None = None,
) -> TenantRecord:
    """Create a new tenant organization."""
    if not name or not name.strip():
        raise ValueError("Tenant name cannot be empty.")
    name = name.strip()
    slug_clean = validate_slug(slug)

    existing = db.query(TenantRecord).filter(
        (TenantRecord.slug == slug_clean) | (TenantRecord.name == name)
    ).first()
    if existing:
        raise ValueError(f"Tenant with name '{name}' or slug '{slug_clean}' already exists.")

    tenant_id = f"TNT-{uuid.uuid4().hex[:12].upper()}"
    settings_json = json.dumps(settings or {})

    tenant = TenantRecord(
        tenant_id=tenant_id,
        name=name,
        slug=slug_clean,
        status="active",
        tier=tier,
        settings=settings_json,
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


def get_tenant(db: Session, tenant_id: str) -> TenantRecord | None:
    """Retrieve tenant by ID or slug."""
    if not tenant_id:
        return None
    return db.query(TenantRecord).filter(
        (TenantRecord.tenant_id == tenant_id) | (TenantRecord.slug == tenant_id)
    ).first()


def get_tenant_by_slug(db: Session, slug: str) -> TenantRecord | None:
    """Retrieve tenant strictly by slug."""
    if not slug:
        return None
    return db.query(TenantRecord).filter(TenantRecord.slug == slug.strip().lower()).first()


def list_tenants(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 50,
    status: str | None = None,
    tier: str | None = None,
) -> tuple[list[TenantRecord], int]:
    """List tenants with pagination and optional status filter."""
    q = db.query(TenantRecord)
    if status:
        q = q.filter(TenantRecord.status == status)
    if tier:
        q = q.filter(TenantRecord.tier == tier)

    total = q.count()
    items = q.order_by(TenantRecord.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


def update_tenant(
    db: Session,
    tenant_id: str,
    *,
    name: str | None = None,
    status: str | None = None,
    tier: str | None = None,
    settings: dict[str, Any] | None = None,
) -> TenantRecord:
    """Update tenant metadata or status (active, suspended, archived)."""
    tenant = get_tenant(db, tenant_id)
    if not tenant:
        raise ValueError(f"Tenant '{tenant_id}' not found.")

    if name is not None and name.strip():
        tenant.name = name.strip()
    if status is not None:
        valid_statuses = {"active", "suspended", "archived"}
        if status not in valid_statuses:
            raise ValueError(f"Invalid status '{status}'. Must be one of {valid_statuses}")
        tenant.status = status
    if tier is not None:
        tenant.tier = tier
    if settings is not None:
        tenant.settings = json.dumps(settings)

    tenant.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(tenant)
    return tenant


def delete_or_archive_tenant(db: Session, tenant_id: str, hard_delete: bool = False) -> bool:
    """Archive tenant (default) or permanently delete."""
    tenant = get_tenant(db, tenant_id)
    if not tenant:
        return False

    if hard_delete:
        db.query(TenantMembershipRecord).filter(TenantMembershipRecord.tenant_id == tenant.tenant_id).delete()
        db.delete(tenant)
    else:
        tenant.status = "archived"
        tenant.updated_at = datetime.now(timezone.utc)

    db.commit()
    return True


def add_user_to_tenant(
    db: Session,
    *,
    tenant_id: str,
    user_id: str,
    tenant_role: str = RoleEnum.VIEWER.value,
) -> TenantMembershipRecord:
    """Grant user membership in a specific tenant."""
    tenant = get_tenant(db, tenant_id)
    if not tenant:
        raise ValueError(f"Tenant '{tenant_id}' not found.")

    user = db.query(UserRecord).filter(UserRecord.user_id == user_id).first()
    if not user:
        raise ValueError(f"User '{user_id}' not found.")

    membership = db.query(TenantMembershipRecord).filter(
        TenantMembershipRecord.tenant_id == tenant.tenant_id,
        TenantMembershipRecord.user_id == user.user_id,
    ).first()

    if membership:
        membership.tenant_role = tenant_role
        membership.is_active = True
    else:
        membership = TenantMembershipRecord(
            membership_id=f"MEM-{uuid.uuid4().hex[:12].upper()}",
            tenant_id=tenant.tenant_id,
            user_id=user.user_id,
            tenant_role=tenant_role,
            is_active=True,
        )
        db.add(membership)

    db.commit()
    db.refresh(membership)
    return membership


def remove_user_from_tenant(db: Session, tenant_id: str, user_id: str) -> bool:
    """Remove user membership from a tenant."""
    membership = db.query(TenantMembershipRecord).filter(
        TenantMembershipRecord.tenant_id == tenant_id,
        TenantMembershipRecord.user_id == user_id,
    ).first()
    if not membership:
        return False
    db.delete(membership)
    db.commit()
    return True


def get_user_tenants(db: Session, user_id: str) -> list[TenantRecord]:
    """Retrieve all tenants a user is actively a member of."""
    memberships = db.query(TenantMembershipRecord).filter(
        TenantMembershipRecord.user_id == user_id,
        TenantMembershipRecord.is_active == True,
    ).all()
    tenant_ids = [m.tenant_id for m in memberships]
    if not tenant_ids:
        return []
    return db.query(TenantRecord).filter(
        TenantRecord.tenant_id.in_(tenant_ids),
        TenantRecord.status == "active",
    ).all()


def get_tenant_users(db: Session, tenant_id: str) -> list[dict[str, Any]]:
    """List all users associated with a specific tenant."""
    memberships = db.query(TenantMembershipRecord).filter(
        TenantMembershipRecord.tenant_id == tenant_id,
        TenantMembershipRecord.is_active == True,
    ).all()
    results = []
    for m in memberships:
        user = db.query(UserRecord).filter(UserRecord.user_id == m.user_id).first()
        if user:
            results.append({
                "membership_id": m.membership_id,
                "user_id": user.user_id,
                "email": user.email,
                "full_name": user.full_name,
                "global_role": user.role,
                "tenant_role": m.tenant_role,
                "joined_at": m.created_at.isoformat(),
            })
    return results

