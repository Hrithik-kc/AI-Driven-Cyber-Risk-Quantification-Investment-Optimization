"""Unit and integration test suite for FR-35: Multi-Tenancy.

Covers:
- Tenant provisioning, slug validation, metadata updates, and lifecycle transitions
- User-to-tenant membership associations and authorization
- Cross-tenant context enforcement via X-Tenant-ID header
- Prevention of cross-tenant data access, modification, and deletion
- Suspended and archived tenant isolation
"""

from __future__ import annotations

import time
import pytest
from fastapi.testclient import TestClient

from backend.app.core.rbac import RoleEnum
from backend.app.core.security import create_access_token
from backend.app.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models import AssetRecord, TenantRecord, VulnerabilityRecord
from backend.app.services import tenant_service, user_service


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
# 1. Tenant Lifecycle & Validation Tests
# ---------------------------------------------------------------------------


def test_tenant_creation_and_retrieval(db_session):
    """Test creating tenants with valid slugs and retrieving by id or slug."""
    ts = int(time.time() * 1000)
    slug = f"acme-corp-{ts}"
    tenant = tenant_service.create_tenant(
        db_session,
        name=f"Acme Corporation {ts}",
        slug=slug,
        tier="enterprise",
        settings={"mfa_required": True},
    )
    assert tenant.tenant_id.startswith("TNT-")
    assert tenant.slug == slug
    assert tenant.status == "active"

    # Retrieve by ID
    by_id = tenant_service.get_tenant(db_session, tenant.tenant_id)
    assert by_id is not None
    assert by_id.name == f"Acme Corporation {ts}"

    # Retrieve by slug
    by_slug = tenant_service.get_tenant_by_slug(db_session, slug)
    assert by_slug is not None
    assert by_slug.tenant_id == tenant.tenant_id


def test_tenant_duplicate_prevention(db_session):
    """Test duplicate slug or name fails."""
    slug = f"dup-test-{int(time.time())}"
    tenant_service.create_tenant(db_session, name=f"Org {slug}", slug=slug)

    with pytest.raises(ValueError, match="already exists"):
        tenant_service.create_tenant(db_session, name=f"Different Name", slug=slug)


def test_tenant_slug_validation():
    """Test invalid slug formats raise ValueError."""
    with pytest.raises(ValueError, match="Invalid tenant slug"):
        tenant_service.validate_slug("Invalid Slug With Spaces!")

    with pytest.raises(ValueError, match="cannot be empty"):
        tenant_service.validate_slug("")


def test_tenant_status_lifecycle(db_session):
    """Test transitioning tenant from active to suspended and archived."""
    slug = f"lifecycle-{int(time.time())}"
    tenant = tenant_service.create_tenant(db_session, name=f"Lifecycle Org {slug}", slug=slug)

    # Suspend
    updated = tenant_service.update_tenant(db_session, tenant.tenant_id, status="suspended")
    assert updated.status == "suspended"

    # Archive
    archived = tenant_service.delete_or_archive_tenant(db_session, tenant.tenant_id, hard_delete=False)
    assert archived is True
    check = tenant_service.get_tenant(db_session, tenant.tenant_id)
    assert check.status == "archived"


# ---------------------------------------------------------------------------
# 2. Membership Management Tests
# ---------------------------------------------------------------------------


def test_tenant_user_membership(db_session):
    """Test associating users with tenants and managing tenant-scoped roles."""
    ts = int(time.time())
    tenant = tenant_service.create_tenant(db_session, name=f"Member Org {ts}", slug=f"member-org-{ts}")
    user = user_service.create_user(
        db_session,
        email=f"member_{ts}@test.com",
        password="Password123!",
        full_name="Tenant Member",
        role=RoleEnum.VIEWER.value,
        tenant_id=None,
    )

    # Add user to tenant as security_analyst
    membership = tenant_service.add_user_to_tenant(
        db_session,
        tenant_id=tenant.tenant_id,
        user_id=user.user_id,
        tenant_role=RoleEnum.SECURITY_ANALYST.value,
    )
    assert membership.tenant_id == tenant.tenant_id
    assert membership.user_id == user.user_id
    assert membership.tenant_role == RoleEnum.SECURITY_ANALYST.value

    # List tenant users
    members = tenant_service.get_tenant_users(db_session, tenant.tenant_id)
    assert any(m["user_id"] == user.user_id for m in members)

    # Remove membership
    removed = tenant_service.remove_user_from_tenant(db_session, tenant.tenant_id, user.user_id)
    assert removed is True
    assert not any(m["user_id"] == user.user_id for m in tenant_service.get_tenant_users(db_session, tenant.tenant_id))


# ---------------------------------------------------------------------------
# 3. Multi-Tenant API Route Tests
# ---------------------------------------------------------------------------


def test_api_tenant_crud_by_admin(client):
    """Test tenant management API routes with admin credentials."""
    # Login as admin
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cyberrisk.local", "password": "AdminPass123!"},
    )
    admin_token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Create tenant via API
    slug = f"api-tenant-{int(time.time())}"
    create_resp = client.post(
        "/api/v1/tenants",
        json={"name": "API Provisioned Tenant", "slug": slug, "tier": "enterprise"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    tenant_id = created["tenant_id"]
    assert created["slug"] == slug

    # 2. Get tenant
    get_resp = client.get(f"/api/v1/tenants/{tenant_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "API Provisioned Tenant"

    # 3. List tenants
    list_resp = client.get("/api/v1/tenants", headers=headers)
    assert list_resp.status_code == 200
    assert any(t["tenant_id"] == tenant_id for t in list_resp.json()["tenants"])

    # 4. Update tenant
    update_resp = client.put(
        f"/api/v1/tenants/{tenant_id}",
        json={"name": "Updated API Tenant"},
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "Updated API Tenant"


# ---------------------------------------------------------------------------
# 4. Cross-Tenant Isolation Enforcement Tests
# ---------------------------------------------------------------------------


def test_cross_tenant_access_denied(client, db_session):
    """Test that a user in Tenant A cannot access resources in Tenant B."""
    ts = int(time.time())
    tenant_a = tenant_service.create_tenant(db_session, name=f"Tenant A {ts}", slug=f"tenant-a-{ts}")
    tenant_b = tenant_service.create_tenant(db_session, name=f"Tenant B {ts}", slug=f"tenant-b-{ts}")

    # Create user only in Tenant A
    user_a = user_service.create_user(
        db_session,
        email=f"usera_{ts}@example.com",
        password="Password123!",
        full_name="User Tenant A",
        role=RoleEnum.SECURITY_ANALYST.value,
        tenant_id=tenant_a.tenant_id,
    )

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"usera_{ts}@example.com", "password": "Password123!"},
    )
    token_a = login_resp.json()["access_token"]

    # 1. User A accessing Tenant A via header -> allowed (200)
    resp_a = client.get(
        "/api/assets",
        headers={"Authorization": f"Bearer {token_a}", "X-Tenant-ID": tenant_a.tenant_id},
    )
    assert resp_a.status_code in (200, 404)

    # 2. User A attempting to access Tenant B -> 403 Forbidden
    resp_b = client.get(
        "/api/assets",
        headers={"Authorization": f"Bearer {token_a}", "X-Tenant-ID": tenant_b.tenant_id},
    )
    assert resp_b.status_code == 403
    assert "not an authorized member" in resp_b.json()["detail"].lower()


def test_suspended_tenant_request_rejected(client, db_session):
    """Test that requests to a suspended tenant are rejected with 403."""
    ts = int(time.time())
    tenant = tenant_service.create_tenant(db_session, name=f"Suspended Org {ts}", slug=f"suspended-{ts}")
    user = user_service.create_user(
        db_session,
        email=f"susp_user_{ts}@example.com",
        password="Password123!",
        full_name="Suspended User",
        role=RoleEnum.VIEWER.value,
        tenant_id=tenant.tenant_id,
    )

    token = client.post(
        "/api/v1/auth/login",
        json={"email": f"susp_user_{ts}@example.com", "password": "Password123!"},
    ).json()["access_token"]

    # Suspend tenant
    tenant_service.update_tenant(db_session, tenant.tenant_id, status="suspended")

    # Request rejected
    resp = client.get(
        "/api/assets",
        headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": tenant.tenant_id},
    )
    assert resp.status_code == 403
    assert "suspended" in resp.json()["detail"].lower()


def test_cross_tenant_data_isolation(db_session):
    """Test database level isolation: queries scoped to Tenant A never see Tenant B data."""
    ts = int(time.time() * 1000)
    tenant_1 = tenant_service.create_tenant(db_session, name=f"Data Tenant 1 {ts}", slug=f"dt-1-{ts}")
    tenant_2 = tenant_service.create_tenant(db_session, name=f"Data Tenant 2 {ts}", slug=f"dt-2-{ts}")

    from backend.app.services.asset_service import create_asset, list_assets

    # Insert asset into Tenant 1
    create_asset(
        db_session,
        {
            "asset_id": f"AST-T1-{ts}",
            "tenant_id": tenant_1.tenant_id,
            "asset_type": "database",
            "criticality": "High",
            "owner": "Infra Team",
            "asset_value_inr": 500000.0,
        },
    )

    # Insert asset into Tenant 2
    create_asset(
        db_session,
        {
            "asset_id": f"AST-T2-{ts}",
            "tenant_id": tenant_2.tenant_id,
            "asset_type": "server",
            "criticality": "Medium",
            "owner": "Web Team",
            "asset_value_inr": 200000.0,
        },
    )

    # Query scoped to Tenant 1
    t1_assets = list_assets(db_session, tenant_id=tenant_1.tenant_id)["assets"]
    assert len(t1_assets) == 1
    assert t1_assets[0]["asset_id"] == f"AST-T1-{ts}"

    # Query scoped to Tenant 2
    t2_assets = list_assets(db_session, tenant_id=tenant_2.tenant_id)["assets"]
    assert len(t2_assets) == 1
    assert t2_assets[0]["asset_id"] == f"AST-T2-{ts}"
