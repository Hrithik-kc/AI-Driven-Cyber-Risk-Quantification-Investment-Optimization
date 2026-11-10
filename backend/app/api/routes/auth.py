"""Authentication API routes (FR-34 RBAC).

Handles user registration, login, token refresh, logout, profile inspection, and password change.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_db
from backend.app.core.rbac import RoleEnum, get_role_permissions
from backend.app.core.security import (
    DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token,
    decode_access_token,
)
from backend.app.models import UserRecord
from backend.app.services import user_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class RegisterRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")
    full_name: str = Field(..., min_length=1, description="Full name of user")
    role: str = Field(default=RoleEnum.VIEWER.value, description="Initial user role")


class LoginRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., description="Valid JWT refresh token")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, description="New password")


class UserOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_superuser: bool
    permissions: list[str]

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str
    user: UserOut


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user account."""
    try:
        user = user_service.create_user(
            db,
            email=req.email,
            password=req.password,
            full_name=req.full_name,
            role=req.role,
        )
        perms = get_role_permissions(user.role)
        return UserOut(
            user_id=user.user_id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            permissions=perms,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate with email and password, returning JWT access and refresh tokens."""
    user = user_service.authenticate_user(db, email=req.email, password=req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = {
        "sub": user.user_id,
        "user_id": user.user_id,
        "email": user.email,
        "role": user.role,
    }
    access_token = create_access_token(claims)
    refresh_token = create_refresh_token(claims)

    perms = get_role_permissions(user.role)
    user_out = UserOut(
        user_id=user.user_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        permissions=perms,
    )
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        refresh_token=refresh_token,
        user=user_out,
    )


@router.post("/refresh")
def refresh_token(req: RefreshRequest, db: Session = Depends(get_db)):
    """Generate new access token using valid refresh token."""
    try:
        payload = decode_access_token(req.refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provided token is not a refresh token.",
            )
        jti = payload.get("jti")
        if jti and user_service.is_token_revoked(db, jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked.",
            )
        user_id = payload.get("sub") or payload.get("user_id")
        user = user_service.get_user_by_id(db, user_id)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is invalid or deactivated.",
            )

        claims = {
            "sub": user.user_id,
            "user_id": user.user_id,
            "email": user.email,
            "role": user.role,
        }
        new_access = create_access_token(claims)
        return {
            "access_token": new_access,
            "token_type": "bearer",
            "expires_in": DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post("/logout")
def logout(
    authorization: str | None = Header(None),
    current_user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke current access token by recording its JTI in the token blocklist."""
    if not authorization or not authorization.startswith("Bearer "):
        return {"status": "success", "detail": "Session closed."}

    raw_token = authorization.split(" ", 1)[1]
    try:
        payload = decode_access_token(raw_token)
        jti = payload.get("jti")
        exp = payload.get("exp")
        expires_at = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else datetime.now(timezone.utc)
        if jti:
            user_service.revoke_token(
                db,
                jti=jti,
                user_id=current_user.user_id,
                expires_at=expires_at,
                reason="user_logout",
            )
    except Exception:
        pass

    return {"status": "success", "detail": "Logged out and token revoked successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: UserRecord = Depends(get_current_user)):
    """Retrieve currently authenticated user profile and active permissions."""
    perms = get_role_permissions(current_user.role)
    return UserOut(
        user_id=current_user.user_id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        is_superuser=current_user.is_superuser,
        permissions=perms,
    )


@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the current user's password."""
    try:
        user_service.change_password(
            db,
            user_id=current_user.user_id,
            old_password=req.old_password,
            new_password=req.new_password,
        )
        return {"status": "success", "detail": "Password updated successfully."}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

