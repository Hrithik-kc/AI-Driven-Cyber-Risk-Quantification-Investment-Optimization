"""User management and authentication service (FR-34 RBAC).

Handles user registration, authentication, profile updates, password resets,
deactivation, role validation, and JWT token blocklisting.
"""

from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.rbac import RoleEnum
from backend.app.core.security import hash_password, verify_password
from backend.app.models import (
    TenantMembershipRecord,
    TenantRecord,
    TokenBlocklistRecord,
    UserRecord,
)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(email: str) -> str:
    """Validate and normalize email string."""
    if not email or not isinstance(email, str):
        raise ValueError("Email address cannot be empty.")
    email = email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise ValueError(f"Invalid email format: '{email}'.")
    return email


def validate_password_strength(password: str) -> None:
    """Validate password meets minimum security guidelines."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")


def create_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    role: str = RoleEnum.VIEWER.value,
    is_superuser: bool = False,
    is_active: bool = True,
    tenant_id: str | None = "default",
) -> UserRecord:
    """Create a new user with secure password hash and optional tenant association."""
    email_clean = validate_email(email)
    validate_password_strength(password)

    existing = db.query(UserRecord).filter(UserRecord.email == email_clean).first()
    if existing:
        raise ValueError(f"User with email '{email_clean}' already exists.")

    valid_roles = {r.value for r in RoleEnum}
    if role not in valid_roles:
        raise ValueError(f"Invalid role '{role}'. Valid roles: {sorted(valid_roles)}")

    user_id = f"USR-{uuid.uuid4().hex[:12].upper()}"
    hashed = hash_password(password)

    user = UserRecord(
        user_id=user_id,
        email=email_clean,
        hashed_password=hashed,
        full_name=full_name.strip(),
        role=role,
        is_active=is_active,
        is_superuser=is_superuser,
    )
    db.add(user)
    db.flush()

    # Link to initial tenant if tenant exists
    if tenant_id:
        tenant = db.query(TenantRecord).filter(TenantRecord.tenant_id == tenant_id).first()
        if tenant:
            membership = TenantMembershipRecord(
                membership_id=f"MEM-{uuid.uuid4().hex[:12].upper()}",
                tenant_id=tenant.tenant_id,
                user_id=user.user_id,
                tenant_role=role,
                is_active=True,
            )
            db.add(membership)

    db.commit()
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> UserRecord | None:
    """Authenticate user credentials and update last login timestamp."""
    if not email or not password:
        return None
    email_clean = email.strip().lower()
    user = db.query(UserRecord).filter(UserRecord.email == email_clean).first()
    if not user or not user.is_active:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return user


def get_user_by_id(db: Session, user_id: str) -> UserRecord | None:
    """Retrieve user by user_id."""
    return db.query(UserRecord).filter(UserRecord.user_id == user_id).first()


def get_user_by_email(db: Session, email: str) -> UserRecord | None:
    """Retrieve user by normalized email."""
    if not email:
        return None
    return db.query(UserRecord).filter(UserRecord.email == email.strip().lower()).first()


def list_users(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 50,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> tuple[list[UserRecord], int]:
    """List users with pagination, optional role/active filters, and search."""
    q = db.query(UserRecord)
    if role:
        q = q.filter(UserRecord.role == role)
    if is_active is not None:
        q = q.filter(UserRecord.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter((UserRecord.email.ilike(pattern)) | (UserRecord.full_name.ilike(pattern)))

    total = q.count()
    users = q.order_by(UserRecord.created_at.desc()).offset(skip).limit(limit).all()
    return users, total


def update_user(
    db: Session,
    user_id: str,
    *,
    full_name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    is_superuser: bool | None = None,
) -> UserRecord:
    """Update user profile fields, role, or active status."""
    user = get_user_by_id(db, user_id)
    if not user:
        raise ValueError(f"User '{user_id}' not found.")

    if full_name is not None:
        user.full_name = full_name.strip()
    if role is not None:
        valid_roles = {r.value for r in RoleEnum}
        if role not in valid_roles:
            raise ValueError(f"Invalid role '{role}'. Valid roles: {sorted(valid_roles)}")
        user.role = role
    if is_active is not None:
        user.is_active = is_active
    if is_superuser is not None:
        user.is_superuser = is_superuser

    user.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    return user


def change_password(
    db: Session,
    user_id: str,
    old_password: str,
    new_password: str,
) -> bool:
    """Verify old password and set new password."""
    user = get_user_by_id(db, user_id)
    if not user:
        raise ValueError(f"User '{user_id}' not found.")

    if not verify_password(old_password, user.hashed_password):
        raise ValueError("Current password verification failed.")

    validate_password_strength(new_password)
    user.hashed_password = hash_password(new_password)
    user.updated_at = datetime.now(timezone.utc)
    db.commit()
    return True


def deactivate_user(db: Session, user_id: str) -> UserRecord:
    """Deactivate a user account."""
    return update_user(db, user_id, is_active=False)


def delete_user(db: Session, user_id: str) -> bool:
    """Permanently delete a user account and associated memberships."""
    user = get_user_by_id(db, user_id)
    if not user:
        return False
    db.query(TenantMembershipRecord).filter(TenantMembershipRecord.user_id == user_id).delete()
    db.delete(user)
    db.commit()
    return True


def revoke_token(
    db: Session,
    *,
    jti: str,
    user_id: str,
    expires_at: datetime,
    reason: str | None = None,
    token_type: str = "access",
) -> TokenBlocklistRecord:
    """Add a JWT token to the revocation blocklist."""
    block = TokenBlocklistRecord(
        jti=jti,
        token_type=token_type,
        user_id=user_id,
        expires_at=expires_at,
        reason=reason,
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


def is_token_revoked(db: Session, jti: str) -> bool:
    """Check if token jti exists in blocklist."""
    if not jti:
        return False
    return db.query(TokenBlocklistRecord).filter(TokenBlocklistRecord.jti == jti).first() is not None

