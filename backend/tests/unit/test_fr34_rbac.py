"""Unit and integration test suite for FR-34: Multi-User Role-Based Access Control (RBAC).

Covers:
- PBKDF2-HMAC-SHA256 password hashing, salting, and constant-time verification
- HS256 JWT access and refresh token creation, decoding, tampering, and expiration
- User registration, login, logout, password change, and deactivation
- Token blocklisting and revocation checks
- Granular permission checking and role-based route guards
- Privilege escalation prevention
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.core.rbac import (
    PermissionEnum,
    RoleEnum,
    get_role_permissions,
    has_permission,
    list_all_roles,
)
from backend.app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from backend.app.database import SessionLocal, get_db, init_db
from backend.app.main import app
from backend.app.models import UserRecord
from backend.app.services import user_service


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Ensure database schema and default records are initialized."""
    init_db()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 1. Cryptographic Security & Password Hashing Tests
# ---------------------------------------------------------------------------


def test_password_hashing_and_verification():
    """Verify PBKDF2-HMAC-SHA256 hashing format and constant-time comparison."""
    password = "SuperSecurePassword123!"
    hashed = hash_password(password)

    assert hashed.startswith("$pbkdf2-sha256$100000$")
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("", hashed) is False

    # Unique salts should produce different hashes for identical passwords
    hashed2 = hash_password(password)
    assert hashed != hashed2
    assert verify_password(password, hashed2) is True


def test_password_hashing_empty_raises():
    """Verify empty password raises ValueError."""
    with pytest.raises(ValueError, match="cannot be empty"):
        hash_password("")


def test_jwt_token_creation_and_decoding():
    """Verify JWT HS256 creation, decoding, and standard claims."""
    payload = {"sub": "USR-TEST-001", "role": "security_analyst", "email": "analyst@test.com"}
    token = create_access_token(payload, expires_delta=timedelta(minutes=15))

    decoded = decode_access_token(token)
    assert decoded["sub"] == "USR-TEST-001"
    assert decoded["role"] == "security_analyst"
    assert "exp" in decoded
    assert "iat" in decoded
    assert "jti" in decoded


def test_jwt_tampering_detection():
    """Verify altered JWT signatures fail validation."""
    payload = {"sub": "USR-TEST-001", "role": "viewer"}
    token = create_access_token(payload)

    parts = token.split(".")
    tampered_token = f"{parts[0]}.{parts[1]}.bad_signature_here"

    with pytest.raises(ValueError, match="Invalid token signature"):
        decode_access_token(tampered_token)


def test_jwt_expired_token():
    """Verify expired tokens are rejected."""
    payload = {"sub": "USR-EXPIRED"}
    token = create_access_token(payload, expires_delta=timedelta(seconds=-10))

    with pytest.raises(ValueError, match="Token has expired"):
        decode_access_token(token)


def test_refresh_token_type():
    """Verify refresh token payload contains 'refresh' type."""
    payload = {"sub": "USR-REFRESH"}
    refresh_tok = create_refresh_token(payload)
    decoded = decode_access_token(refresh_tok)
    assert decoded.get("type") == "refresh"


# ---------------------------------------------------------------------------
# 2. RBAC Roles & Permissions Model Tests
# ---------------------------------------------------------------------------


def test_role_permissions_assignment():
    """Verify granular role-to-permission mappings."""
    # Super Admin has all permissions
    super_admin_perms = get_role_permissions(RoleEnum.SUPER_ADMIN)
    assert PermissionEnum.SYSTEM_MANAGE.value in super_admin_perms
    assert PermissionEnum.USER_MANAGE.value in super_admin_perms
    assert PermissionEnum.TENANT_MANAGE.value in super_admin_perms
    assert PermissionEnum.WEBHOOK_MANAGE.value in super_admin_perms

    # Security Analyst permissions
    analyst_perms = get_role_permissions(RoleEnum.SECURITY_ANALYST)
    assert PermissionEnum.ASSET_MANAGE.value in analyst_perms
    assert PermissionEnum.VULN_MANAGE.value in analyst_perms
    assert PermissionEnum.MONITORING_VIEW.value in analyst_perms
    assert PermissionEnum.USER_MANAGE.value not in analyst_perms

    # Risk Manager permissions
    risk_perms = get_role_permissions(RoleEnum.RISK_MANAGER)
    assert PermissionEnum.SIMULATION_RUN.value in risk_perms
    assert PermissionEnum.OPTIMIZER_RUN.value in risk_perms
    assert PermissionEnum.GOVERNANCE_MANAGE.value in risk_perms

    # Viewer permissions
    viewer_perms = get_role_permissions(RoleEnum.VIEWER)
    assert PermissionEnum.DASHBOARD_VIEW.value in viewer_perms
    assert PermissionEnum.REPORT_VIEW.value in viewer_perms
    assert PermissionEnum.SIMULATION_RUN.value not in viewer_perms
    assert PermissionEnum.USER_MANAGE.value not in viewer_perms


def test_has_permission_helper():
    """Verify helper function for checking role capabilities."""
    assert has_permission(RoleEnum.SUPER_ADMIN, PermissionEnum.USER_MANAGE) is True
    assert has_permission(RoleEnum.ADMIN, PermissionEnum.USER_MANAGE) is True
    assert has_permission(RoleEnum.VIEWER, PermissionEnum.USER_MANAGE) is False
    assert has_permission(RoleEnum.VIEWER, PermissionEnum.DASHBOARD_VIEW) is True


# ---------------------------------------------------------------------------
# 3. User Service CRUD & Authentication Logic
# ---------------------------------------------------------------------------


def test_user_service_registration_and_auth(db_session):
    """Test user creation, duplicate prevention, and password verification."""
    email = f"test_{int(time.time())}@example.com"
    user = user_service.create_user(
        db_session,
        email=email,
        password="ValidPassword123!",
        full_name="Test Engineer",
        role=RoleEnum.SECURITY_ANALYST.value,
    )
    assert user.user_id.startswith("USR-")
    assert user.email == email
    assert user.role == RoleEnum.SECURITY_ANALYST.value
    assert user.is_active is True

    # Duplicate registration fails
    with pytest.raises(ValueError, match="already exists"):
        user_service.create_user(
            db_session,
            email=email,
            password="AnotherPassword123!",
            full_name="Duplicate",
        )

    # Short password fails
    with pytest.raises(ValueError, match="at least 8 characters"):
        user_service.create_user(
            db_session,
            email="short@example.com",
            password="123",
            full_name="Short Pass",
        )

    # Successful authentication
    authed = user_service.authenticate_user(db_session, email, "ValidPassword123!")
    assert authed is not None
    assert authed.user_id == user.user_id
    assert authed.last_login_at is not None

    # Failed authentication with wrong password
    assert user_service.authenticate_user(db_session, email, "WrongPassword!") is None


def test_user_password_change(db_session):
    """Test updating user password with verification."""
    email = f"pwchange_{int(time.time())}@example.com"
    user = user_service.create_user(
        db_session,
        email=email,
        password="OldPassword123!",
        full_name="Password Changer",
    )

    # Wrong old password fails
    with pytest.raises(ValueError, match="Current password verification failed"):
        user_service.change_password(db_session, user.user_id, "BadOldPass!", "NewPassword123!")

    # Correct old password succeeds
    success = user_service.change_password(db_session, user.user_id, "OldPassword123!", "NewPassword123!")
    assert success is True

    # Login with new password succeeds
    assert user_service.authenticate_user(db_session, email, "NewPassword123!") is not None


# ---------------------------------------------------------------------------
# 4. Authentication API Endpoints Tests
# ---------------------------------------------------------------------------


def test_api_auth_register_and_login(client):
    """Test /api/v1/auth/register and /api/v1/auth/login workflow."""
    email = f"api_user_{int(time.time())}@cyberrisk.local"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "API Test User",
            "role": "risk_manager",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["email"] == email
    assert reg_data["role"] == "risk_manager"
    assert PermissionEnum.ASSESSMENTS_EXECUTE.value in reg_data["permissions"]

    # Login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert "access_token" in login_data
    assert "refresh_token" in login_data
    assert login_data["token_type"] == "bearer"
    assert login_data["user"]["email"] == email

    access_token = login_data["access_token"]

    # Verify /api/v1/auth/me with bearer token
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # Test token refresh
    ref_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert ref_resp.status_code == 200
    assert "access_token" in ref_resp.json()


def test_api_auth_logout_revokes_token(client):
    """Test that logout revokes access token so subsequent use is denied."""
    email = f"logout_user_{int(time.time())}@cyberrisk.local"
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "PasswordToRevoke123!",
            "full_name": "Logout Tester",
            "role": "viewer",
        },
    )

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "PasswordToRevoke123!"},
    )
    token = login_resp.json()["access_token"]

    # Token works before logout
    pre_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert pre_logout.status_code == 200

    # Logout
    logout_resp = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_resp.status_code == 200

    # Token is rejected after logout
    post_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert post_logout.status_code == 401
    assert "revoked" in post_logout.json()["detail"].lower()


# ---------------------------------------------------------------------------
# 5. RBAC Route Guards & Privilege Escalation Tests
# ---------------------------------------------------------------------------


def test_rbac_guard_enforcement_and_privilege_escalation(client):
    """Test that a viewer cannot access admin user management and cannot escalate privileges."""
    viewer_email = f"viewer_{int(time.time())}@cyberrisk.local"
    client.post(
        "/api/v1/auth/register",
        json={
            "email": viewer_email,
            "password": "ViewerPassword123!",
            "full_name": "Viewer Only",
            "role": "viewer",
        },
    )
    viewer_token = client.post(
        "/api/v1/auth/login",
        json={"email": viewer_email, "password": "ViewerPassword123!"},
    ).json()["access_token"]

    # 1. Viewer trying to list all users -> 403 Forbidden
    list_resp = client.get("/api/v1/users", headers={"Authorization": f"Bearer {viewer_token}"})
    assert list_resp.status_code == 403
    assert "access denied" in list_resp.json()["detail"].lower()

    # 2. Viewer trying to create an admin user -> 403 Forbidden
    create_resp = client.post(
        "/api/v1/users",
        json={
            "email": f"hacked_{int(time.time())}@cyberrisk.local",
            "password": "Password123!",
            "full_name": "Escalated User",
            "role": "super_admin",
        },
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert create_resp.status_code == 403

    # 3. Super Admin logs in and can access user management
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cyberrisk.local", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    admin_list = client.get("/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_list.status_code == 200
    assert admin_list.json()["total"] >= 1
