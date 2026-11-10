"""Shared FastAPI dependencies, database sessions, authentication guards, and RBAC / Multi-tenancy context."""

from __future__ import annotations

import os
import secrets
from typing import Annotated, Any, Callable

from fastapi import Depends, Header, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.rbac import (
    PermissionEnum,
    RoleEnum,
    get_role_permissions,
    has_permission,
)
from backend.app.core.security import decode_access_token
from backend.app.database import get_db
from backend.app.models import (
    TenantMembershipRecord,
    TenantRecord,
    TokenBlocklistRecord,
    UserRecord,
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
http_bearer = HTTPBearer(auto_error=False)


def verify_api_key(
    header_key: Annotated[str | None, Security(api_key_header)] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> bool:
    """Validate API key when configured via API_KEY or CYBER_RISK_API_KEY environment variables.

    When API_KEY is set:
        - Accepts 'X-API-Key: <key>' or 'Authorization: Bearer <key>'
        - Uses constant-time comparison (secrets.compare_digest) to prevent timing attacks.
        - Raises HTTP 401 Unauthorized if invalid or missing.
    When API_KEY is not set (default development mode):
        - Allows requests to proceed without authentication.
    """
    configured_key = os.getenv("API_KEY") or os.getenv("CYBER_RISK_API_KEY")
    if not configured_key:
        return True

    provided_key = header_key
    if not provided_key and authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            provided_key = parts[1]
        elif len(parts) == 1:
            provided_key = parts[0]

    if not provided_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing required API key. Provide via 'X-API-Key' or 'Authorization: Bearer <key>'.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    if not secrets.compare_digest(provided_key, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key provided.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    return True


# ---------------------------------------------------------------------------
# FR-34 RBAC & Authentication Dependencies
# ---------------------------------------------------------------------------


def get_current_user(
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(http_bearer)] = None,
    db: Session = Depends(get_db),
) -> UserRecord:
    """Resolve authenticated user from JWT Bearer token.

    - If token is present: strictly verifies signature, expiration, blocklist, and active user.
    - If token is missing: in development/test fallback mode (ENFORCE_AUTH != 'true'),
      returns or seeds the default system administrator account for backwards compatibility.
    - If ENFORCE_AUTH == 'true' and token is missing: raises 401 Unauthorized.
    """
    if auth and auth.credentials:
        token = auth.credentials
        try:
            payload = decode_access_token(token)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid or expired authentication token: {e}",
                headers={"WWW-Authenticate": "Bearer"},
            )

        jti = payload.get("jti")
        if jti:
            blocked = db.query(TokenBlocklistRecord).filter(TokenBlocklistRecord.jti == jti).first()
            if blocked:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication token has been revoked.",
                    headers={"WWW-Authenticate": "Bearer"},
                )

        user_id = payload.get("sub") or payload.get("user_id")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token payload missing subject identifier.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = db.query(UserRecord).filter(UserRecord.user_id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account does not exist.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is deactivated.",
            )
        return user

    # No token provided: check if enforcement is active
    if os.getenv("ENFORCE_AUTH", "false").lower() in ("true", "1"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide 'Authorization: Bearer <token>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Dev/Test fallback: find or return default super admin user
    default_admin = db.query(UserRecord).filter(UserRecord.user_id == "USR-ADMIN01").first()
    if not default_admin:
        default_admin = UserRecord(
            user_id="USR-ADMIN01",
            email="admin@cyberrisk.local",
            hashed_password="$pbkdf2-sha256$default_admin_hash",
            full_name="Default System Administrator",
            role=RoleEnum.SUPER_ADMIN.value,
            is_active=True,
            is_superuser=True,
        )
    return default_admin


def require_role(*allowed_roles: str | RoleEnum) -> Callable[[UserRecord], UserRecord]:
    """Dependency factory that enforces minimum role membership."""
    target_roles = {r.value if isinstance(r, RoleEnum) else str(r) for r in allowed_roles}

    def _role_checker(user: UserRecord = Depends(get_current_user)) -> UserRecord:
        if user.is_superuser or user.role == RoleEnum.SUPER_ADMIN.value:
            return user
        if user.role not in target_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. User role '{user.role}' lacks permission. Required: {sorted(target_roles)}",
            )
        return user

    return _role_checker


def require_permission(*required_permissions: str | PermissionEnum) -> Callable[[UserRecord], UserRecord]:
    """Dependency factory that enforces granular permissions."""
    perms = [p.value if isinstance(p, PermissionEnum) else str(p) for p in required_permissions]

    def _permission_checker(user: UserRecord = Depends(get_current_user)) -> UserRecord:
        if user.is_superuser or user.role == RoleEnum.SUPER_ADMIN.value:
            return user
        for perm in perms:
            if not has_permission(user.role, perm):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Missing required permission '{perm}'.",
                )
        return user

    return _permission_checker


# ---------------------------------------------------------------------------
# FR-35 Multi-Tenancy Dependencies
# ---------------------------------------------------------------------------


def get_current_tenant(
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
    current_user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> str:
    """Resolve and enforce tenant isolation context.

    - Resolves tenant_id from 'X-Tenant-ID' header or defaults to 'default'.
    - Verifies tenant exists and is not suspended/archived.
    - Verifies current user has an active membership in the tenant (unless super_admin).
    - Prevents cross-tenant data access.
    """
    tenant_id = (x_tenant_id or "default").strip()

    tenant = db.query(TenantRecord).filter(
        (TenantRecord.tenant_id == tenant_id) | (TenantRecord.slug == tenant_id)
    ).first()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{tenant_id}' not found.",
        )
    if tenant.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Tenant '{tenant.tenant_id}' is {tenant.status} and cannot process requests.",
        )

    # Super admin has global tenant access
    if current_user.is_superuser or current_user.role == RoleEnum.SUPER_ADMIN.value:
        return tenant.tenant_id

    # Verify user membership in this tenant
    membership = db.query(TenantMembershipRecord).filter(
        TenantMembershipRecord.tenant_id == tenant.tenant_id,
        TenantMembershipRecord.user_id == current_user.user_id,
        TenantMembershipRecord.is_active == True,
    ).first()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User '{current_user.email}' is not an authorized member of tenant '{tenant.name}'.",
        )

    return tenant.tenant_id


__all__ = [
    "get_db",
    "verify_api_key",
    "get_current_user",
    "require_role",
    "require_permission",
    "get_current_tenant",
]
