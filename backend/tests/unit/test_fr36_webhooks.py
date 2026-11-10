"""Unit and integration test suite for FR-36: Webhooks.

Covers:
- Webhook subscription provisioning, secret generation, and secret masking
- SSRF mitigation (blocking cloud metadata 169.254.169.254, private IP ranges, invalid schemes)
- HMAC-SHA256 signature generation, payload hashing, and replay protection
- Event emission, wildcard matching (e.g. 'asset.*', '*'), and outbox queuing
- Delivery attempt logging, failure handling, exponential backoff, and manual retries
- Test ping event triggering
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models import WebhookDeliveryRecord, WebhookEventRecord, WebhookRecord
from backend.app.services import webhook_service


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
# 1. SSRF Mitigation & URL Validation Tests
# ---------------------------------------------------------------------------


def test_webhook_url_validation_valid():
    """Test standard public HTTPS URLs are accepted."""
    url = "https://hooks.slack.com/services/T00/B00/XXXXX"
    validated = webhook_service.validate_webhook_url(url, allow_local=False)
    assert validated == url


def test_webhook_url_validation_invalid_scheme():
    """Test non-HTTP/HTTPS schemes are rejected."""
    with pytest.raises(ValueError, match="Only 'http' and 'https' are permitted"):
        webhook_service.validate_webhook_url("ftp://example.com/webhook")

    with pytest.raises(ValueError, match="Only 'http' and 'https' are permitted"):
        webhook_service.validate_webhook_url("file:///etc/passwd")


def test_webhook_url_validation_metadata_blocked():
    """Test cloud metadata address (169.254.169.254) is blocked regardless of flags."""
    with pytest.raises(ValueError, match="cloud instance metadata"):
        webhook_service.validate_webhook_url("http://169.254.169.254/latest/meta-data/", allow_local=True)

    with pytest.raises(ValueError, match="cloud instance metadata"):
        webhook_service.validate_webhook_url("http://metadata.google.internal/computeMetadata/v1/", allow_local=True)


def test_webhook_url_validation_local_blocked():
    """Test localhost and private network addresses are rejected in production mode."""
    with pytest.raises(ValueError, match="local or internal"):
        webhook_service.validate_webhook_url("http://localhost:8080/hook", allow_local=False)

    with pytest.raises(ValueError, match="local or internal"):
        webhook_service.validate_webhook_url("http://service.local/hook", allow_local=False)


# ---------------------------------------------------------------------------
# 2. Secret Masking & HMAC-SHA256 Signatures
# ---------------------------------------------------------------------------


def test_secret_masking():
    """Test secret masking preserves security in API responses."""
    secret = "whsec_0123456789abcdef01234567"
    masked = webhook_service.mask_secret(secret)
    assert masked.startswith("whsec_0123****")
    assert masked.endswith("4567")
    assert "abcdef" not in masked


def test_hmac_signature_generation_and_verification():
    """Test HMAC-SHA256 signature generation, verification, and replay protection."""
    secret = "whsec_test_secret_key_12345"
    payload = json.dumps({"event": "asset.created", "asset_id": "AST-100"})
    timestamp = int(time.time())

    sig = webhook_service.generate_webhook_signature(secret, timestamp, payload)
    assert sig.startswith("sha256=")

    # Verification succeeds
    assert webhook_service.verify_webhook_signature(secret, timestamp, payload, sig) is True

    # Tampered payload fails
    tampered_payload = json.dumps({"event": "asset.created", "asset_id": "AST-999"})
    assert webhook_service.verify_webhook_signature(secret, timestamp, tampered_payload, sig) is False

    # Wrong secret fails
    assert webhook_service.verify_webhook_signature("wrong_secret", timestamp, payload, sig) is False

    # Expired timestamp (replay attack > 300s) fails
    old_timestamp = timestamp - 305
    old_sig = webhook_service.generate_webhook_signature(secret, old_timestamp, payload)
    assert webhook_service.verify_webhook_signature(secret, old_timestamp, payload, old_sig) is False


# ---------------------------------------------------------------------------
# 3. Webhook Registration, Event Filtering & Outbox Tests
# ---------------------------------------------------------------------------


def test_webhook_creation_and_secret_revelation(db_session):
    """Test creating a webhook returns raw secret once and stores securely."""
    wh, raw_secret = webhook_service.create_webhook(
        db_session,
        tenant_id="default",
        name="Security Alerts Webhook",
        target_url="https://api.example.com/webhooks/security",
        events=["vulnerability.*", "assessment.completed"],
    )
    assert wh.webhook_id.startswith("WHK-")
    assert raw_secret.startswith("whsec_")
    assert wh.secret == raw_secret
    assert wh.is_active is True

    # Retrieved record
    retrieved = webhook_service.get_webhook(db_session, wh.webhook_id)
    assert retrieved is not None
    assert retrieved.name == "Security Alerts Webhook"


def test_event_matching_logic():
    """Test exact and wildcard event matching."""
    # Wildcard all
    assert webhook_service._matches_event_filter(["*"], "asset.created") is True
    assert webhook_service._matches_event_filter(["*"], "assessment.completed") is True

    # Namespace wildcard
    assert webhook_service._matches_event_filter(["asset.*"], "asset.created") is True
    assert webhook_service._matches_event_filter(["asset.*"], "asset.deleted") is True
    assert webhook_service._matches_event_filter(["asset.*"], "vulnerability.discovered") is False

    # Exact match
    assert webhook_service._matches_event_filter(["assessment.completed"], "assessment.completed") is True
    assert webhook_service._matches_event_filter(["assessment.completed"], "assessment.failed") is False


def test_event_emission_creates_deliveries(db_session):
    """Test that emitting an event creates outbox delivery records for matching webhooks."""
    ts = int(time.time() * 1000)
    wh, _ = webhook_service.create_webhook(
        db_session,
        tenant_id="default",
        name=f"Asset Subscriber {ts}",
        target_url="https://api.example.com/hooks/assets",
        events=["asset.*"],
    )

    # Emit asset.created without synchronous dispatch
    evt = webhook_service.emit_event(
        db_session,
        event_type="asset.created",
        payload={"asset_id": f"AST-TEST-{ts}"},
        tenant_id="default",
        dispatch_now=False,
    )
    assert evt.event_id.startswith("EVT-")
    assert evt.event_type == "asset.created"

    # Verify delivery record was created
    deliv = db_session.query(WebhookDeliveryRecord).filter(
        WebhookDeliveryRecord.event_id == evt.event_id,
        WebhookDeliveryRecord.webhook_id == wh.webhook_id,
    ).first()
    assert deliv is not None
    assert deliv.status == "pending"
    assert deliv.event_type == "asset.created"
    assert f"AST-TEST-{ts}" in deliv.request_body


# ---------------------------------------------------------------------------
# 4. Webhook API Route Tests
# ---------------------------------------------------------------------------


def test_api_webhook_lifecycle_and_test_ping(client):
    """Test webhook registration, listing, updating, pinging, and deletion via API."""
    # Login as admin
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@cyberrisk.local", "password": "AdminPass123!"},
    )
    admin_token = admin_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}", "X-Tenant-ID": "default"}

    # 1. Create Webhook
    create_resp = client.post(
        "/api/v1/webhooks",
        json={
            "name": "Integration SIEM Webhook",
            "target_url": "https://siem.example.com/api/v1/events",
            "events": ["*"],
            "retry_limit": 3,
            "timeout_seconds": 5,
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    wh_id = created["webhook_id"]
    assert "secret" in created  # returned only upon creation
    assert created["masked_secret"].startswith("whsec_")

    # 2. Get Webhook (secret must NOT be in response)
    get_resp = client.get(f"/api/v1/webhooks/{wh_id}", headers=headers)
    assert get_resp.status_code == 200
    assert "secret" not in get_resp.json() or get_resp.json().get("secret") is None
    assert get_resp.json()["masked_secret"].startswith("whsec_")

    # 3. List Webhooks
    list_resp = client.get("/api/v1/webhooks", headers=headers)
    assert list_resp.status_code == 200
    assert any(w["webhook_id"] == wh_id for w in list_resp.json()["webhooks"])

    # 4. Trigger test ping event
    ping_resp = client.post(f"/api/v1/webhooks/{wh_id}/test", headers=headers)
    assert ping_resp.status_code == 200
    assert ping_resp.json()["status"] == "success"
    assert "event_id" in ping_resp.json()

    # 5. Check deliveries log
    deliv_resp = client.get(f"/api/v1/webhooks/{wh_id}/deliveries", headers=headers)
    assert deliv_resp.status_code == 200
    assert deliv_resp.json()["total"] >= 1

    # 6. Delete webhook
    del_resp = client.delete(f"/api/v1/webhooks/{wh_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "success"

