"""Tests for Super Admin System Health Monitoring API (/api/v1/admin/system-health).

Verifies:
- Operational health response schema (process, db, worker, queue, timestamp).
- Decoupled API availability (DB failure does NOT crash API or report API process down).
- RBAC role protection (only super_admin authorized; viewer/risk_manager rejected with 403).
- Honest reporting of unconfigured worker and queue infrastructure.
"""

from __future__ import annotations

import time
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.app.main import app
from backend.app.core.rbac import RoleEnum
from backend.app.database import init_db
from backend.app.services.system_health_service import check_system_health

client = TestClient(app)
init_db()


def _get_token_for_role(role: str, email_prefix: str) -> str:
    """Helper to register and login a test user with a given role."""
    email = f"{email_prefix}_{int(time.time() * 1000)}@cyberrisk.local"
    password = "TestPassword123!"
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": f"Test {role.title()}",
            "role": role,
        },
    )
    if reg_resp.status_code == 200:
        return reg_resp.json()["access_token"]

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return login_resp.json()["access_token"]


def test_admin_system_health_super_admin_success():
    """Verify super_admin can query system health with complete metrics."""
    # admin@cyberrisk.local is seeded during init_db
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cyberrisk.local", "password": "AdminPass123!"},
    )
    if login_resp.status_code == 200:
        admin_token = login_resp.json()["access_token"]
    else:
        admin_token = _get_token_for_role(RoleEnum.SUPER_ADMIN.value, "super_admin_test")

    headers = {"Authorization": f"Bearer {admin_token}"}

    resp = client.get("/api/v1/admin/system-health", headers=headers)
    assert resp.status_code == 200
    data = resp.json()

    # 1. API & Overall Status
    assert data["status"] in ("healthy", "degraded")
    assert data["api_status"] == "healthy"
    assert data["service"] == "Cyber Risk Quantification Platform"

    # 2. Process Status
    assert data["process"]["status"] == "running"
    assert isinstance(data["process"]["pid"], int)
    assert data["process"]["pid"] > 0
    assert "Uvicorn supervisor not independently queried" in data["process"]["note"]
    assert data["process"]["uptime_seconds"] >= 0.0

    # 3. Database Connectivity
    assert data["database"]["status"] == "connected"
    assert isinstance(data["database"]["latency_ms"], (int, float))
    assert data["database"]["latency_ms"] >= 0.0
    assert data["database"]["error"] is None

    # 4. Background Worker (Honest: Not Configured)
    assert data["worker"]["status"] == "not_configured"
    assert "No background worker daemon configured" in data["worker"]["details"]

    # 5. Worker Queue Latency (Honest: Not Configured / N/A)
    assert data["queue"]["status"] == "not_configured"
    assert data["queue"]["latency_ms"] is None

    # 6. Timestamp
    assert "timestamp" in data
    assert "T" in data["timestamp"]


def test_admin_system_health_alias_endpoint():
    """Verify /api/admin/system-health alias functions identically."""
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cyberrisk.local", "password": "AdminPass123!"},
    )
    admin_token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    resp = client.get("/api/admin/system-health", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["api_status"] == "healthy"


def test_admin_system_health_decoupled_db_failure():
    """Verify database disconnect does NOT report API down or crash endpoint."""
    mock_db = MagicMock()
    mock_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("Database locked / unreachable"))

    result = check_system_health(mock_db)

    # API process remains healthy, while system status is degraded and database is disconnected
    assert result["api_status"] == "healthy"
    assert result["status"] == "degraded"
    assert result["database"]["status"] == "disconnected"
    assert result["database"]["latency_ms"] is None
    assert "Database query failed: OperationalError" in result["database"]["error"]
    assert result["process"]["status"] == "running"


def test_admin_system_health_forbidden_for_viewer():
    """Verify non-super-admin roles are rejected with 403 Forbidden."""
    viewer_token = _get_token_for_role(RoleEnum.VIEWER.value, "viewer_guard_test")
    headers = {"Authorization": f"Bearer {viewer_token}"}

    resp = client.get("/api/v1/admin/system-health", headers=headers)
    assert resp.status_code == 403
    assert "access denied" in resp.json()["detail"].lower()


def test_admin_system_health_forbidden_for_risk_manager():
    """Verify risk_manager role cannot access super admin system health."""
    rm_token = _get_token_for_role(RoleEnum.RISK_MANAGER.value, "rm_guard_test")
    headers = {"Authorization": f"Bearer {rm_token}"}

    resp = client.get("/api/v1/admin/system-health", headers=headers)
    assert resp.status_code == 403
    assert "access denied" in resp.json()["detail"].lower()
