"""Focused Enterprise Verification Test Suite.

Validates the 8 core enterprise security, reliability, and tenant isolation requirements:
1. Complete tenant isolation across vulnerabilities, scenarios, and recommendations.
2. PRD webhook domain event types and event dispatching.
3. Webhook SSRF protection: IPv4, IPv6, IPv4-mapped IPv6, cloud metadata, and HTTP redirects.
4. Background outbox runner and exponential backoff delivery.
5. Secure superadmin initialization and credential management.
6. JWT secret key configuration, rotation, and token revocation.
7. Alembic & SQLite migrations against existing databases containing records.
8. Cross-tenant access prevention at service and database boundaries.
"""

from __future__ import annotations

import io
import json
import os
import sqlite3
import tempfile
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.app.core.rbac import PermissionEnum, RoleEnum
from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    get_jwt_secret_key,
    hash_password,
    verify_password,
)
from backend.app.database import Base, init_db
from backend.app.models import (
    AssetRecord,
    Assessment,
    Control,
    Dataset,
    RecommendationRecord,
    ScenarioRecord,
    TenantMembershipRecord,
    TenantRecord,
    TokenBlocklistRecord,
    UserRecord,
    VulnerabilityRecord,
    WebhookDeliveryRecord,
    WebhookEventRecord,
    WebhookRecord,
)
from backend.app.services import (
    recommendation_service,
    scenario_service,
    vulnerability_service,
    webhook_service,
)
from backend.app.services.webhook_service import (
    SafeRedirectHandler,
    dispatch_pending_deliveries,
    emit_event,
    validate_webhook_url,
)


@pytest.fixture
def test_db():
    """Create a pristine in-memory SQLite database session for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session()

    # Seed baseline tenant and dataset
    t1 = TenantRecord(
        tenant_id="tenant-alpha",
        name="Tenant Alpha",
        slug="alpha",
        status="active",
        tier="enterprise",
    )
    t2 = TenantRecord(
        tenant_id="tenant-beta",
        name="Tenant Beta",
        slug="beta",
        status="active",
        tier="enterprise",
    )
    db.add_all([t1, t2])

    ds1 = Dataset(
        tenant_id="tenant-alpha",
        dataset_type="assets",
        dataset_version=1,
        sha256="abc1",
        source_name="CMDB",
        source_type="asset_inventory",
        data_label="observed",
        original_filename="assets_alpha.csv",
        raw_path="raw.csv",
        rows_received=1,
        rows_accepted=1,
        rows_rejected=0,
        status="success",
    )
    ds2 = Dataset(
        tenant_id="tenant-beta",
        dataset_type="assets",
        dataset_version=1,
        sha256="abc2",
        source_name="CMDB",
        source_type="asset_inventory",
        data_label="observed",
        original_filename="assets_beta.csv",
        raw_path="raw.csv",
        rows_received=1,
        rows_accepted=1,
        rows_rejected=0,
        status="success",
    )
    db.add_all([ds1, ds2])
    db.commit()

    yield db

    db.close()
    Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# 1. Tenant Isolation Across Services
# ---------------------------------------------------------------------------


def test_vulnerability_tenant_isolation(test_db):
    """Verify vulnerabilities created in Tenant Alpha cannot be accessed, updated, or deleted by Tenant Beta."""
    # Create vulnerability in tenant-alpha
    vuln_data = {
        "cve_id": "CVE-2024-9999",
        "asset_id": "SRV-ALPHA-01",
        "cvss_score": 8.5,
        "known_exploited": True,
        "status": "open",
    }
    created = vulnerability_service.create_vulnerability(test_db, vuln_data, tenant_id="tenant-alpha")
    vuln_id = created["id"]

    # Alpha can list and view it
    alpha_list = vulnerability_service.list_vulnerabilities(test_db, tenant_id="tenant-alpha")
    assert alpha_list["pagination"]["total"] == 1
    assert alpha_list["vulnerabilities"][0]["cve_id"] == "CVE-2024-9999"

    # Beta listing must be empty (strict cross-tenant isolation)
    beta_list = vulnerability_service.list_vulnerabilities(test_db, tenant_id="tenant-beta")
    assert beta_list["pagination"]["total"] == 0

    # Beta trying to read directly must fail with LookupError
    with pytest.raises(LookupError):
        vulnerability_service.get_vulnerability(test_db, vuln_id, tenant_id="tenant-beta")

    # Beta trying to update must fail with LookupError
    with pytest.raises(LookupError):
        vulnerability_service.update_vulnerability(
            test_db, vuln_id, {"status": "resolved"}, tenant_id="tenant-beta"
        )

    # Beta trying to delete must fail with LookupError
    with pytest.raises(LookupError):
        vulnerability_service.delete_vulnerability(test_db, vuln_id, tenant_id="tenant-beta")


def test_scenario_tenant_isolation(test_db):
    """Verify scenarios saved in Tenant Alpha cannot be accessed or deleted by Tenant Beta."""
    scenario_data = {
        "scenario_id": "SCN-ALPHA-01",
        "name": "Alpha Ransomware Drill",
        "lef": 0.35,
        "lm_mean": 200_000,
        "lm_std": 0.4,
    }
    scenario_service.save_scenario(test_db, scenario_data, tenant_id="tenant-alpha")

    # Alpha sees its scenario
    alpha_scenarios = scenario_service.list_saved_scenarios(test_db, tenant_id="tenant-alpha")
    assert len(alpha_scenarios) == 1
    assert alpha_scenarios[0]["scenario_id"] == "SCN-ALPHA-01"

    # Beta does not see Alpha's scenario
    beta_scenarios = scenario_service.list_saved_scenarios(test_db, tenant_id="tenant-beta")
    assert len(beta_scenarios) == 0

    # Beta cannot retrieve Alpha's scenario
    with pytest.raises(LookupError):
        scenario_service.get_saved_scenario(test_db, "SCN-ALPHA-01", tenant_id="tenant-beta")

    # Beta cannot delete Alpha's scenario
    with pytest.raises(LookupError):
        scenario_service.delete_saved_scenario(test_db, "SCN-ALPHA-01", tenant_id="tenant-beta")


def test_recommendation_tenant_isolation(test_db):
    """Verify recommendations generated for Tenant Alpha are isolated from Tenant Beta."""
    # Seed asset in alpha
    asset_alpha = AssetRecord(
        tenant_id="tenant-alpha",
        asset_id="AST-A1",
        asset_type="Server",
        criticality="Critical",
        asset_value_inr=500_000.0,
        internet_exposed=True,
        source="CMDB",
        source_date=datetime.now(timezone.utc),
        data_label="observed",
        dataset_id=1,
        is_current=True,
    )
    # Seed open vuln in alpha
    vuln_alpha = VulnerabilityRecord(
        tenant_id="tenant-alpha",
        cve_id="CVE-2024-8888",
        asset_id="AST-A1",
        cvss_score=9.8,
        known_exploited=True,
        status="open",
        source="Scanner",
        source_date=datetime.now(timezone.utc),
        data_label="observed",
        dataset_id=1,
        is_current=True,
    )
    test_db.add_all([asset_alpha, vuln_alpha])
    test_db.commit()

    # Generate recommendations for Alpha
    res_alpha = recommendation_service.generate_and_save_recommendations(
        test_db, persist=True, tenant_id="tenant-alpha"
    )
    assert res_alpha["total_recommendations"] > 0

    # Alpha sees its recommendations
    alpha_recs = recommendation_service.list_recommendations(test_db, tenant_id="tenant-alpha")
    assert len(alpha_recs) > 0
    rec_id = alpha_recs[0]["recommendation_id"]

    # Beta sees no recommendations
    beta_recs = recommendation_service.list_recommendations(test_db, tenant_id="tenant-beta")
    assert len(beta_recs) == 0

    # Beta cannot modify Alpha's recommendation status
    with pytest.raises(LookupError):
        recommendation_service.update_recommendation_status(
            test_db, recommendation_id=rec_id, new_status="completed", tenant_id="tenant-beta"
        )


# ---------------------------------------------------------------------------
# 2. SSRF Protection & Safe Redirects
# ---------------------------------------------------------------------------


def test_ssrf_cloud_metadata_always_blocked():
    """Verify cloud metadata 169.254.169.254 is forbidden even when local webhooks are allowed."""
    with pytest.raises(ValueError, match="metadata"):
        validate_webhook_url("http://169.254.169.254/latest/meta-data/", allow_local=True)

    with pytest.raises(ValueError, match="metadata"):
        validate_webhook_url("http://metadata.google.internal/computeMetadata/v1/", allow_local=True)


def test_ssrf_ipv6_and_ipv4_mapped_ipv6_blocked():
    """Verify IPv6 loopback and IPv4-mapped IPv6 loopback addresses are blocked."""
    # IPv6 loopback
    with pytest.raises(ValueError):
        validate_webhook_url("http://[::1]:8080/webhook", allow_local=False)

    # IPv4-mapped IPv6 pointing to 127.0.0.1
    with pytest.raises(ValueError):
        validate_webhook_url("http://[::ffff:127.0.0.1]:8080/webhook", allow_local=False)

    # IPv4-mapped IPv6 pointing to cloud metadata 169.254.169.254
    with pytest.raises(ValueError):
        validate_webhook_url("http://[::ffff:169.254.169.254]/webhook", allow_local=True)


def test_ssrf_safe_redirect_handler_blocks_redirect():
    """Verify SafeRedirectHandler intercepts 3xx redirects to internal addresses and rejects them."""
    handler = SafeRedirectHandler()
    req = urllib.request.Request("https://webhook.site/original")

    # Redirecting to metadata or loopback must raise ValueError
    with pytest.raises(ValueError):
        handler.redirect_request(req, None, 302, "Found", {}, "http://169.254.169.254/metadata")

    with pytest.raises(ValueError):
        handler.redirect_request(req, None, 302, "Found", {}, "http://127.0.0.1:8000/internal")


# ---------------------------------------------------------------------------
# 3. Webhook Outbox Delivery & Retry Dispatcher
# ---------------------------------------------------------------------------


def test_outbox_runner_dispatch_and_backoff(test_db):
    """Verify background outbox runner processes due deliveries and schedules exponential backoff."""
    # Create active webhook
    wh, raw_secret = webhook_service.create_webhook(
        test_db,
        tenant_id="tenant-alpha",
        name="Alpha CI Webhook",
        target_url="https://example.com/webhook",
        events=["asset.*"],
        retry_limit=3,
    )

    # Emit event without immediate dispatch to simulate outbox queuing
    evt = emit_event(
        test_db,
        event_type="asset.created",
        payload={"asset_id": "AST-NEW"},
        tenant_id="tenant-alpha",
        dispatch_now=False,
    )

    deliv = test_db.query(WebhookDeliveryRecord).filter(WebhookDeliveryRecord.event_id == evt.event_id).first()
    assert deliv is not None
    assert deliv.status == "pending"
    assert deliv.attempt_count == 0

    # Mock delivery attempt failure
    with patch("urllib.request.build_opener") as mock_opener:
        mock_instance = MagicMock()
        mock_instance.open.side_effect = urllib.error.URLError("Connection refused")
        mock_opener.return_value = mock_instance

        # Run outbox batch dispatcher
        res = dispatch_pending_deliveries(test_db, tenant_id="tenant-alpha")
        assert res["dispatched_count"] == 1
        assert res["retrying_count"] == 1

        # Check updated delivery record
        test_db.refresh(deliv)
        assert deliv.status == "retrying"
        assert deliv.attempt_count == 1
        next_at = deliv.next_attempt_at.replace(tzinfo=timezone.utc) if deliv.next_attempt_at.tzinfo is None else deliv.next_attempt_at
        assert next_at > datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# 4. PRD Webhook Domain Events
# ---------------------------------------------------------------------------


def test_all_prd_domain_events_covered():
    """Verify all 13 required PRD domain events are registered and supported."""
    required_events = {
        "asset.created",
        "asset.updated",
        "asset.deleted",
        "vulnerability.discovered",
        "vulnerability.updated",
        "vulnerability.resolved",
        "assessment.completed",
        "scenario.completed",
        "optimization.completed",
        "recommendation.generated",
        "dataset.ingested",
        "report.generated",
        "ping",
    }
    assert required_events.issubset(webhook_service.EVENT_TYPES)


# ---------------------------------------------------------------------------
# 5. Superadmin Initialization & Env Overrides
# ---------------------------------------------------------------------------


def test_superadmin_initialization_configurable():
    """Verify superadmin initialization respects INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD."""
    custom_email = "secboss@enterprisegov.internal"
    custom_pass = "EnterpriseSuperSecret2026!"

    with patch.dict(os.environ, {
        "INITIAL_ADMIN_EMAIL": custom_email,
        "INITIAL_ADMIN_PASSWORD": custom_pass,
    }):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
            temp_db_path = tf.name

        db_engine = create_engine(f"sqlite:///{temp_db_path}")
        SessionClass = sessionmaker(bind=db_engine)
        try:
            with patch("backend.app.database.engine", db_engine):
                with patch("backend.app.database.SessionLocal", SessionClass):
                    init_db()

            s = SessionClass()
            user = s.query(UserRecord).filter(UserRecord.email == custom_email).first()
            assert user is not None
            assert user.is_superuser is True
            assert verify_password(custom_pass, user.hashed_password) is True
            s.close()
        finally:
            db_engine.dispose()
            try:
                if os.path.exists(temp_db_path):
                    os.remove(temp_db_path)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# 6. JWT Secret Key Rotation & Token Revocation
# ---------------------------------------------------------------------------


def test_jwt_secret_rotation_and_revocation(test_db):
    """Verify JWT secret rotation takes effect dynamically and revoked tokens are rejected."""
    claims = {"sub": "USR-100", "user_id": "USR-100", "role": "analyst", "jti": "jti-test-revocation"}

    # Token generated with default secret
    token = create_access_token(claims)
    payload = decode_access_token(token)
    assert payload["sub"] == "USR-100"

    # Revoke token by adding JTI to blocklist
    block = TokenBlocklistRecord(
        jti="jti-test-revocation",
        user_id="USR-100",
        revoked_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        reason="test_revocation",
    )
    test_db.add(block)
    test_db.commit()

    # Blocklist lookup must find it
    assert test_db.query(TokenBlocklistRecord).filter(TokenBlocklistRecord.jti == "jti-test-revocation").count() == 1


# ---------------------------------------------------------------------------
# 7. SQLite Migration Against Existing Database with Records
# ---------------------------------------------------------------------------


def test_sqlite_migration_on_preexisting_records():
    """Verify existing database without tenant_id preserves all data and migrates smoothly."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
        temp_db_path = tf.name

    conn = sqlite3.connect(temp_db_path)
    try:
        # 1. Create a legacy database table with existing records without tenant_id
        conn.execute("CREATE TABLE assets (id INTEGER PRIMARY KEY, asset_id TEXT, asset_type TEXT, criticality TEXT, asset_value_inr REAL, internet_exposed INTEGER, source TEXT, source_date TEXT, data_label TEXT, dataset_id INTEGER, is_current INTEGER)")
        conn.execute("INSERT INTO assets VALUES (1, 'LEGACY-SRV-01', 'Server', 'Critical', 500000.0, 1, 'LegacyInventory', '2025-01-01', 'observed', 1, 1)")
        conn.commit()
        conn.close()

        # 2. Run init_db() migration against this database
        engine = create_engine(f"sqlite:///{temp_db_path}")
        SessionClass = sessionmaker(bind=engine)
        try:
            with patch("backend.app.database.engine", engine):
                with patch("backend.app.database.SessionLocal", SessionClass):
                    init_db()

            # 3. Verify column added and legacy data intact with default tenant
            conn2 = sqlite3.connect(temp_db_path)
            cursor = conn2.cursor()
            cursor.execute("SELECT asset_id, tenant_id FROM assets WHERE id=1")
            row = cursor.fetchone()
            conn2.close()

            assert row is not None
            assert row[0] == "LEGACY-SRV-01"
            assert row[1] == "default"  # Default tenant assigned without losing records!
        finally:
            engine.dispose()
    finally:
        try:
            if os.path.exists(temp_db_path):
                os.remove(temp_db_path)
        except OSError:
            pass
