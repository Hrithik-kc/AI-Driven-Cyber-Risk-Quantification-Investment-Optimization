"""Webhook management and reliable delivery service (FR-36).

Provides webhook registration, SSRF security validation, event emission,
HMAC-SHA256 signature calculation, exponential backoff retries, and delivery logging.
"""

from __future__ import annotations

import fnmatch
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import (
    WebhookDeliveryRecord,
    WebhookEventRecord,
    WebhookRecord,
)

# Supported domain events
EVENT_TYPES = {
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

BLOCKED_IP_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),  # Link-local / Cloud metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


_NAT64_WKP = ipaddress.ip_network("64:ff9b::/96")


def _extract_nat64_ipv4(ip_obj: ipaddress.IPv6Address) -> ipaddress.IPv4Address | None:
    """If *ip_obj* is inside the NAT64 well-known prefix (64:ff9b::/96),
    extract and return the embedded IPv4 address.  Otherwise return None."""
    if ip_obj in _NAT64_WKP:
        v4_int = int(ip_obj) & 0xFFFFFFFF
        return ipaddress.IPv4Address(v4_int)
    return None


def _is_ip_address_blocked(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Check if an IP address belongs to loopback, private, link-local, or cloud metadata ranges."""
    # NAT64 well-known prefix (64:ff9b::/96) wraps a public IPv4 inside an
    # IPv6 address.  Python ipaddress may classify the outer IPv6 as reserved,
    # but the embedded IPv4 is a regular public address.  Evaluate that instead.
    if isinstance(ip_obj, ipaddress.IPv6Address):
        nat64_v4 = _extract_nat64_ipv4(ip_obj)
        if nat64_v4 is not None:
            return _is_ip_address_blocked(nat64_v4)

    if (
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return True

    # Unpack IPv4-mapped IPv6 address (e.g. ::ffff:127.0.0.1 or ::ffff:169.254.169.254)
    mapped_v4 = getattr(ip_obj, "ipv4_mapped", None)
    if mapped_v4 is not None:
        if (
            mapped_v4.is_loopback
            or mapped_v4.is_private
            or mapped_v4.is_link_local
            or mapped_v4.is_multicast
            or mapped_v4.is_reserved
            or mapped_v4.is_unspecified
        ):
            return True
        for net in BLOCKED_IP_NETWORKS:
            if mapped_v4 in net:
                return True

    for net in BLOCKED_IP_NETWORKS:
        if ip_obj in net:
            return True

    return False


def validate_webhook_url(url: str, allow_local: bool | None = None) -> str:
    """Validate webhook URL against SSRF, IPv6/IPv4 private networks, and protocol restrictions."""
    if not url or not isinstance(url, str):
        raise ValueError("Webhook target URL cannot be empty.")
    url = url.strip()

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Invalid URL scheme '{parsed.scheme}'. Only 'http' and 'https' are permitted.")
    if not parsed.hostname:
        raise ValueError("Webhook target URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    raw_host = hostname.strip("[]")

    if allow_local is None:
        allow_local = os.getenv("ALLOW_LOCAL_WEBHOOKS", "false").lower() in ("true", "1")

    # Cloud metadata service is ALWAYS blocked regardless of local development flags
    if raw_host == "169.254.169.254" or "metadata.google.internal" in hostname:
        raise ValueError("Requests to cloud instance metadata services are forbidden.")

    # Check direct IP literals (IPv4 and IPv6)
    try:
        direct_ip = ipaddress.ip_address(raw_host)
        if str(direct_ip) == "169.254.169.254" or getattr(direct_ip, "ipv4_mapped", None) == ipaddress.ip_address("169.254.169.254"):
            raise ValueError("Requests to cloud instance metadata services are forbidden.")
        if not allow_local and _is_ip_address_blocked(direct_ip):
            raise ValueError(f"Webhook target IP '{raw_host}' is within restricted private network range.")
    except ValueError as ve:
        # Re-raise if our blocked check raised it
        if "forbidden" in str(ve) or "restricted" in str(ve):
            raise
        # Not a direct IP literal; continue to hostname domain checks

    if not allow_local:
        if hostname == "localhost" or hostname.endswith(".local") or hostname.endswith(".internal"):
            raise ValueError(f"Webhook target '{hostname}' resolves to a local or internal network address.")
        try:
            # Resolve DNS IP addresses
            addr_info = socket.getaddrinfo(hostname, None)
            for item in addr_info:
                ip_str = item[4][0]
                ip_obj = ipaddress.ip_address(ip_str)
                if _is_ip_address_blocked(ip_obj):
                    raise ValueError(f"Webhook target IP '{ip_str}' is within restricted private network range.")
        except socket.gaierror:
            pass  # If resolution fails in sandbox/offline, let runtime handle connect failure

    return url


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Custom HTTP redirect handler that re-validates redirect URLs against SSRF policies."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        # Re-validate destination URL against SSRF policy before following redirect
        validate_webhook_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def mask_secret(secret: str) -> str:
    """Mask secret for secure display in API responses (never reveal plaintext)."""
    if not secret:
        return "whsec_****"
    core = secret.replace("whsec_", "", 1) if secret.startswith("whsec_") else secret
    if len(core) <= 8:
        return "whsec_****"
    return f"whsec_{core[:4]}****{core[-4:]}"


def generate_webhook_signature(secret: str, timestamp: int, payload_json: str) -> str:
    """Generate HMAC-SHA256 signature: hmac_sha256(secret, '{timestamp}.{payload_json}')."""
    signed_payload = f"{timestamp}.{payload_json}".encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return f"sha256={sig}"


def verify_webhook_signature(
    secret: str,
    timestamp: int,
    payload_json: str,
    signature_header: str,
    max_drift_seconds: int = 300,
) -> bool:
    """Verify HMAC-SHA256 signature and protect against replay attacks."""
    now = int(time.time())
    if abs(now - timestamp) > max_drift_seconds:
        return False

    expected = generate_webhook_signature(secret, timestamp, payload_json)
    return secrets.compare_digest(expected, signature_header)


# ---------------------------------------------------------------------------
# Webhook Registration & Management
# ---------------------------------------------------------------------------


def create_webhook(
    db: Session,
    *,
    tenant_id: str = "default",
    name: str,
    target_url: str,
    events: list[str],
    retry_limit: int = 5,
    timeout_seconds: int = 10,
    created_by: str | None = None,
) -> tuple[WebhookRecord, str]:
    """Register a new webhook subscription. Returns tuple of (webhook_record, raw_secret)."""
    if not name or not name.strip():
        raise ValueError("Webhook name cannot be empty.")
    name = name.strip()
    clean_url = validate_webhook_url(target_url)

    if not events:
        events = ["*"]

    webhook_id = f"WHK-{uuid.uuid4().hex[:12].upper()}"
    raw_secret = f"whsec_{secrets.token_hex(24)}"

    webhook = WebhookRecord(
        webhook_id=webhook_id,
        tenant_id=tenant_id,
        name=name,
        target_url=clean_url,
        secret=raw_secret,
        events=json.dumps(events),
        is_active=True,
        retry_limit=max(1, min(10, retry_limit)),
        timeout_seconds=max(2, min(30, timeout_seconds)),
        created_by=created_by,
    )
    db.add(webhook)
    db.commit()
    db.refresh(webhook)
    return webhook, raw_secret


def get_webhook(db: Session, webhook_id: str, tenant_id: str | None = None) -> WebhookRecord | None:
    """Retrieve webhook by ID with optional tenant scope."""
    q = db.query(WebhookRecord).filter(WebhookRecord.webhook_id == webhook_id)
    if tenant_id:
        q = q.filter(WebhookRecord.tenant_id == tenant_id)
    return q.first()


def list_webhooks(
    db: Session,
    tenant_id: str = "default",
    skip: int = 0,
    limit: int = 50,
    is_active: bool | None = None,
) -> tuple[list[WebhookRecord], int]:
    """List webhooks for tenant with pagination."""
    q = db.query(WebhookRecord).filter(WebhookRecord.tenant_id == tenant_id)
    if is_active is not None:
        q = q.filter(WebhookRecord.is_active == is_active)
    total = q.count()
    items = q.order_by(WebhookRecord.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


def update_webhook(
    db: Session,
    webhook_id: str,
    *,
    name: str | None = None,
    target_url: str | None = None,
    events: list[str] | None = None,
    is_active: bool | None = None,
    retry_limit: int | None = None,
    timeout_seconds: int | None = None,
    tenant_id: str | None = None,
) -> WebhookRecord:
    """Update webhook subscription settings."""
    wh = get_webhook(db, webhook_id, tenant_id)
    if not wh:
        raise ValueError(f"Webhook '{webhook_id}' not found.")

    if name is not None and name.strip():
        wh.name = name.strip()
    if target_url is not None:
        wh.target_url = validate_webhook_url(target_url)
    if events is not None:
        wh.events = json.dumps(events)
    if is_active is not None:
        wh.is_active = is_active
    if retry_limit is not None:
        wh.retry_limit = max(1, min(10, retry_limit))
    if timeout_seconds is not None:
        wh.timeout_seconds = max(2, min(30, timeout_seconds))

    wh.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(wh)
    return wh


def delete_webhook(db: Session, webhook_id: str, tenant_id: str | None = None) -> bool:
    """Remove a webhook subscription and related logs."""
    wh = get_webhook(db, webhook_id, tenant_id)
    if not wh:
        return False
    db.query(WebhookDeliveryRecord).filter(WebhookDeliveryRecord.webhook_id == webhook_id).delete()
    db.delete(wh)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Event Emission & Dispatch
# ---------------------------------------------------------------------------


def _matches_event_filter(subscribed_events: list[str], event_type: str) -> bool:
    """Check if event_type matches subscribed wildcards or exact names."""
    for pattern in subscribed_events:
        if pattern == "*" or pattern == event_type:
            return True
        if fnmatch.fnmatch(event_type, pattern):
            return True
    return False


def emit_event(
    db: Session,
    *,
    event_type: str,
    payload: dict[str, Any],
    tenant_id: str = "default",
    dispatch_now: bool = False,
) -> WebhookEventRecord:
    """Emit a domain event into outbox and create deliveries for subscribed webhooks."""
    event_id = f"EVT-{uuid.uuid4().hex[:12].upper()}"
    payload_clean = json.dumps(payload, default=str)

    evt = WebhookEventRecord(
        event_id=event_id,
        tenant_id=tenant_id,
        event_type=event_type,
        payload=payload_clean,
        occurred_at=datetime.now(timezone.utc),
        status="pending",
    )
    db.add(evt)
    db.flush()

    # Find active webhooks for this tenant matching event_type
    active_webhooks = db.query(WebhookRecord).filter(
        WebhookRecord.tenant_id == tenant_id,
        WebhookRecord.is_active == True,
    ).all()

    deliveries = []
    for wh in active_webhooks:
        try:
            subscribed = json.loads(wh.events)
        except Exception:
            subscribed = ["*"]

        if _matches_event_filter(subscribed, event_type):
            deliv = WebhookDeliveryRecord(
                delivery_id=f"DEL-{uuid.uuid4().hex[:12].upper()}",
                webhook_id=wh.webhook_id,
                event_id=evt.event_id,
                tenant_id=tenant_id,
                target_url=wh.target_url,
                event_type=event_type,
                request_body=payload_clean,
                status="pending",
                attempt_count=0,
                max_attempts=wh.retry_limit,
                next_attempt_at=datetime.now(timezone.utc),
            )
            db.add(deliv)
            deliveries.append(deliv)

    db.commit()
    db.refresh(evt)

    if dispatch_now and deliveries:
        for d in deliveries:
            _execute_delivery(db, d)

    return evt


def _execute_delivery(db: Session, delivery: WebhookDeliveryRecord) -> WebhookDeliveryRecord:
    """Execute HTTP POST delivery attempt with HMAC signature and backoff logging."""
    wh = db.query(WebhookRecord).filter(WebhookRecord.webhook_id == delivery.webhook_id).first()
    if not wh or not wh.is_active:
        delivery.status = "failed"
        delivery.last_error = "Webhook disabled or deleted."
        db.commit()
        return delivery

    now_ts = int(time.time())
    body_str = delivery.request_body or "{}"
    signature = generate_webhook_signature(wh.secret, now_ts, body_str)

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "CyberRisk-Quant-Platform/2.1 WebhookBot",
        "X-Webhook-ID": wh.webhook_id,
        "X-Event-ID": delivery.event_id,
        "X-Event-Type": delivery.event_type,
        "X-Timestamp": str(now_ts),
        "X-Signature-SHA256": signature,
    }
    delivery.request_headers = json.dumps(headers)
    delivery.attempt_count += 1

    start_time = time.perf_counter()
    try:
        req = urllib.request.Request(
            delivery.target_url,
            data=body_str.encode("utf-8"),
            headers=headers,
            method="POST",
        )
        opener = urllib.request.build_opener(SafeRedirectHandler())
        with opener.open(req, timeout=wh.timeout_seconds) as resp:
            duration = (time.perf_counter() - start_time) * 1000
            delivery.duration_ms = round(duration, 2)
            delivery.response_status_code = resp.status
            delivery.response_body = resp.read()[:2048].decode("utf-8", errors="replace")
            delivery.status = "success"
            delivery.delivered_at = datetime.now(timezone.utc)
            wh.last_triggered_at = datetime.now(timezone.utc)
            wh.failure_count = 0
    except urllib.error.HTTPError as e:
        duration = (time.perf_counter() - start_time) * 1000
        delivery.duration_ms = round(duration, 2)
        delivery.response_status_code = e.code
        delivery.response_body = e.read()[:2048].decode("utf-8", errors="replace")
        delivery.last_error = f"HTTP Error {e.code}: {e.reason}"
        _schedule_retry_or_fail(delivery, wh)
    except Exception as exc:
        duration = (time.perf_counter() - start_time) * 1000
        delivery.duration_ms = round(duration, 2)
        delivery.last_error = str(exc)
        _schedule_retry_or_fail(delivery, wh)

    db.commit()
    db.refresh(delivery)
    return delivery


def _schedule_retry_or_fail(delivery: WebhookDeliveryRecord, wh: WebhookRecord) -> None:
    """Calculate exponential backoff for next attempt or mark delivery failed."""
    if delivery.attempt_count < delivery.max_attempts:
        delivery.status = "retrying"
        backoff_seconds = (2 ** delivery.attempt_count) * 5
        delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
    else:
        delivery.status = "failed"
        wh.failure_count += 1


def dispatch_pending_deliveries(
    db: Session,
    max_batch: int = 50,
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """Process due pending and retrying webhook deliveries in background outbox runner.

    Selects deliveries where status in ('pending', 'retrying') and next_attempt_at <= now,
    ordered by next_attempt_at ascending, up to max_batch records.
    """
    now = datetime.now(timezone.utc)
    q = db.query(WebhookDeliveryRecord).filter(
        WebhookDeliveryRecord.status.in_(["pending", "retrying"]),
        WebhookDeliveryRecord.next_attempt_at <= now,
    )
    if tenant_id:
        q = q.filter(WebhookDeliveryRecord.tenant_id == tenant_id)

    pending_list = q.order_by(WebhookDeliveryRecord.next_attempt_at.asc()).limit(max_batch).all()

    dispatched = 0
    succeeded = 0
    failed = 0
    still_retrying = 0

    for delivery in pending_list:
        dispatched += 1
        _execute_delivery(db, delivery)
        if delivery.status == "success":
            succeeded += 1
        elif delivery.status == "failed":
            failed += 1
        elif delivery.status == "retrying":
            still_retrying += 1

    return {
        "dispatched_count": dispatched,
        "succeeded_count": succeeded,
        "failed_count": failed,
        "retrying_count": still_retrying,
        "processed_at": now.isoformat(),
    }


def retry_delivery(db: Session, delivery_id: str) -> WebhookDeliveryRecord:
    """Manually retry a failed or pending webhook delivery."""
    delivery = db.query(WebhookDeliveryRecord).filter(
        WebhookDeliveryRecord.delivery_id == delivery_id
    ).first()
    if not delivery:
        raise ValueError(f"Delivery '{delivery_id}' not found.")
    return _execute_delivery(db, delivery)


def list_deliveries(
    db: Session,
    *,
    webhook_id: str | None = None,
    tenant_id: str = "default",
    status: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[WebhookDeliveryRecord], int]:
    """Retrieve delivery history logs for audit and troubleshooting."""
    q = db.query(WebhookDeliveryRecord).filter(WebhookDeliveryRecord.tenant_id == tenant_id)
    if webhook_id:
        q = q.filter(WebhookDeliveryRecord.webhook_id == webhook_id)
    if status:
        q = q.filter(WebhookDeliveryRecord.status == status)

    total = q.count()
    items = q.order_by(WebhookDeliveryRecord.created_at.desc()).offset(skip).limit(limit).all()
    return items, total
