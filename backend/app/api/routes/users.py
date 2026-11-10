"""User administration API routes (FR-34 RBAC).

Allows administrators to list, inspect, create, update, and deactivate users.
Protected by role-based access control policies.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_db, require_permission, require_role
from backend.app.core.rbac import PermissionEnum, RoleEnum, get_role_permissions
from backend.app.models import UserRecord
from backend.app.services import user_service

router = APIRouter(prefix="/api/v1/users", tags=["users"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class CreateUserRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="Initial password")
    full_name: str = Field(..., min_length=1, description="Full name")
    role: str = Field(default=RoleEnum.VIEWER.value, description="Assigned role")
    is_active: bool = Field(default=True, description="Account active status")
    is_superuser: bool = Field(default=False, description="Superuser flag")
    tenant_id: str | None = Field(default="default", description="Associated initial tenant ID")


class UpdateUserRequest(BaseModel):
    full_name: str | None = None
    role: str | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserDetailOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_superuser: bool
    permissions: list[str]

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    total: int
    users: list[UserDetailOut]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=UserListResponse)
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.USER_VIEW)),
    db: Session = Depends(get_db),
):
    """List users with pagination and search filters (requires user_view permission)."""
    users, total = user_service.list_users(
        db, skip=skip, limit=limit, role=role, is_active=is_active, search=search
    )
    items = [
        UserDetailOut(
            user_id=u.user_id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            is_active=u.is_active,
            is_superuser=u.is_superuser,
            permissions=get_role_permissions(u.role),
        )
        for u in users
    ]
    return UserListResponse(total=total, users=items)


@router.post("", response_model=UserDetailOut, status_code=status.HTTP_201_CREATED)
def create_user(
    req: CreateUserRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.USER_MANAGE)),
    db: Session = Depends(get_db),
):
    """Create a new user account (requires user_manage permission)."""
    # Prevent non-superusers from creating superusers
    if req.is_superuser and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only super administrators can create superuser accounts.",
        )
    try:
        user = user_service.create_user(
            db,
            email=req.email,
            password=req.password,
            full_name=req.full_name,
            role=req.role,
            is_superuser=req.is_superuser,
            is_active=req.is_active,
            tenant_id=req.tenant_id,
        )
        return UserDetailOut(
            user_id=user.user_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            permissions=get_role_permissions(user.role),
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{user_id}", response_model=UserDetailOut)
def get_user(
    user_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.USER_VIEW)),
    db: Session = Depends(get_db),
):
    """Retrieve details for a specific user."""
    user = user_service.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")
    return UserDetailOut(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        permissions=get_role_permissions(user.role),
    )


@router.put("/{user_id}", response_model=UserDetailOut)
def update_user(
    user_id: str,
    req: UpdateUserRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.USER_MANAGE)),
    db: Session = Depends(get_db),
):
    """Update user properties (requires user_manage permission)."""
    # Prevent non-superusers from elevating to superuser
    if req.is_superuser and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only super administrators can grant superuser privileges.",
        )
    try:
        user = user_service.update_user(
            db,
            user_id,
            full_name=req.full_name,
            role=req.role,
            is_active=req.is_active,
            is_superuser=req.is_superuser,
        )
        return UserDetailOut(
            user_id=user.user_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            permissions=get_role_permissions(user.role),
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{user_id}")
def delete_user(
    user_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.USER_MANAGE)),
    db: Session = Depends(get_db),
):
    """Deactivate or remove a user account."""
    if user_id == current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete or deactivate your own active session account.",
        )
    success = user_service.delete_user(db, user_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User '{user_id}' not found.")
    return {"status": "success", "detail": f"User '{user_id}' deleted."}

