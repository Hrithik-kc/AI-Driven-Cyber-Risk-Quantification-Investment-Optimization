"""Webhook management and delivery API routes (FR-36 Webhooks).

Provides endpoints to create, list, inspect, update, and delete webhook subscriptions,
trigger test ping events, and view/retry delivery outbox attempts.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant, get_current_user, get_db, require_permission
from backend.app.core.rbac import PermissionEnum
from backend.app.models import UserRecord, WebhookDeliveryRecord, WebhookRecord
from backend.app.services import webhook_service

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class CreateWebhookRequest(BaseModel):
    name: str = Field(..., min_length=2, description="Webhook subscription name")
    target_url: str = Field(..., description="Destination endpoint URL (must be HTTPS/HTTP)")
    events: list[str] = Field(
        default=["*"],
        description="Subscribed events or wildcards (e.g. ['asset.*', 'assessment.completed'])",
    )
    retry_limit: int = Field(default=5, ge=1, le=10, description="Max delivery attempts")
    timeout_seconds: int = Field(default=10, ge=2, le=30, description="Request timeout seconds")


class UpdateWebhookRequest(BaseModel):
    name: str | None = None
    target_url: str | None = None
    events: list[str] | None = None
    is_active: bool | None = None
    retry_limit: int | None = Field(None, ge=1, le=10)
    timeout_seconds: int | None = Field(None, ge=2, le=30)


class WebhookOut(BaseModel):
    webhook_id: str
    tenant_id: str
    name: str
    target_url: str
    masked_secret: str
    events: list[str]
    is_active: bool
    retry_limit: int
    timeout_seconds: int
    created_at: str
    last_triggered_at: str | None = None
    failure_count: int

    model_config = {"from_attributes": True}


class WebhookCreateResponse(WebhookOut):
    secret: str = Field(..., description="Plaintext secret returned ONLY upon creation for HMAC configuration")


class WebhookListResponse(BaseModel):
    total: int
    webhooks: list[WebhookOut]


class DeliveryOut(BaseModel):
    delivery_id: str
    webhook_id: str
    event_id: str
    tenant_id: str
    event_type: str
    target_url: str
    status: str
    attempt_count: int
    max_attempts: int
    response_status_code: int | None = None
    duration_ms: float
    last_error: str | None = None
    created_at: str
    delivered_at: str | None = None

    model_config = {"from_attributes": True}


class DeliveryListResponse(BaseModel):
    total: int
    deliveries: list[DeliveryOut]


def _format_webhook(wh: WebhookRecord) -> WebhookOut:
    try:
        events = json.loads(wh.events)
    except Exception:
        events = ["*"]
    return WebhookOut(
        webhook_id=wh.webhook_id,
        tenant_id=wh.tenant_id,
        name=wh.name,
        target_url=wh.target_url,
        masked_secret=webhook_service.mask_secret(wh.secret),
        events=events,
        is_active=wh.is_active,
        retry_limit=wh.retry_limit,
        timeout_seconds=wh.timeout_seconds,
        created_at=wh.created_at.isoformat(),
        last_triggered_at=wh.last_triggered_at.isoformat() if wh.last_triggered_at else None,
        failure_count=wh.failure_count,
    )


def _format_delivery(d: WebhookDeliveryRecord) -> DeliveryOut:
    return DeliveryOut(
        delivery_id=d.delivery_id,
        webhook_id=d.webhook_id,
        event_id=d.event_id,
        tenant_id=d.tenant_id,
        event_type=d.event_type,
        target_url=d.target_url,
        status=d.status,
        attempt_count=d.attempt_count,
        max_attempts=d.max_attempts,
        response_status_code=d.response_status_code,
        duration_ms=d.duration_ms,
        last_error=d.last_error,
        created_at=d.created_at.isoformat(),
        delivered_at=d.delivered_at.isoformat() if d.delivered_at else None,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("", response_model=WebhookCreateResponse, status_code=status.HTTP_201_CREATED)
def create_webhook_endpoint(
    req: CreateWebhookRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Register a new webhook subscription. Returns secret once for HMAC signing."""
    try:
        wh, raw_secret = webhook_service.create_webhook(
            db,
            tenant_id=tenant_id,
            name=req.name,
            target_url=req.target_url,
            events=req.events,
            retry_limit=req.retry_limit,
            timeout_seconds=req.timeout_seconds,
            created_by=current_user.user_id,
        )
        wh_dict = _format_webhook(wh).model_dump()
        wh_dict["secret"] = raw_secret
        return WebhookCreateResponse(**wh_dict)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("", response_model=WebhookListResponse)
def list_webhooks_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    is_active: bool | None = None,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_READ)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """List webhooks registered for the current tenant."""
    items, total = webhook_service.list_webhooks(
        db, tenant_id=tenant_id, skip=skip, limit=limit, is_active=is_active
    )
    return WebhookListResponse(total=total, webhooks=[_format_webhook(wh) for wh in items])


@router.get("/deliveries", response_model=DeliveryListResponse)
def list_all_deliveries_endpoint(
    status_filter: str | None = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_READ)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """View all webhook delivery logs for current tenant."""
    deliveries, total = webhook_service.list_deliveries(
        db, tenant_id=tenant_id, status=status_filter, skip=skip, limit=limit
    )
    return DeliveryListResponse(total=total, deliveries=[_format_delivery(d) for d in deliveries])


@router.get("/{webhook_id}", response_model=WebhookOut)
def get_webhook_endpoint(
    webhook_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_READ)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve details for a specific webhook (secret is masked)."""
    wh = webhook_service.get_webhook(db, webhook_id, tenant_id=tenant_id)
    if not wh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Webhook '{webhook_id}' not found.")
    return _format_webhook(wh)


@router.put("/{webhook_id}", response_model=WebhookOut)
def update_webhook_endpoint(
    webhook_id: str,
    req: UpdateWebhookRequest,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Update webhook properties."""
    try:
        wh = webhook_service.update_webhook(
            db,
            webhook_id,
            name=req.name,
            target_url=req.target_url,
            events=req.events,
            is_active=req.is_active,
            retry_limit=req.retry_limit,
            timeout_seconds=req.timeout_seconds,
            tenant_id=tenant_id,
        )
        return _format_webhook(wh)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.delete("/{webhook_id}")
def delete_webhook_endpoint(
    webhook_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Delete a webhook subscription."""
    success = webhook_service.delete_webhook(db, webhook_id, tenant_id=tenant_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Webhook '{webhook_id}' not found.")
    return {"status": "success", "detail": f"Webhook '{webhook_id}' deleted."}


@router.post("/{webhook_id}/test")
def test_webhook_endpoint(
    webhook_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Emit a test 'ping' event to verify webhook connectivity."""
    wh = webhook_service.get_webhook(db, webhook_id, tenant_id=tenant_id)
    if not wh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Webhook '{webhook_id}' not found.")

    evt = webhook_service.emit_event(
        db,
        event_type="ping",
        payload={
            "message": "Ping test from Cyber Risk Quantification Platform",
            "webhook_id": wh.webhook_id,
            "target_url": wh.target_url,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        tenant_id=tenant_id,
        dispatch_now=True,
    )
    return {"status": "success", "event_id": evt.event_id, "detail": "Test ping event dispatched."}


@router.get("/{webhook_id}/deliveries", response_model=DeliveryListResponse)
def list_webhook_deliveries_endpoint(
    webhook_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_READ)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """View delivery logs for a specific webhook."""
    wh = webhook_service.get_webhook(db, webhook_id, tenant_id=tenant_id)
    if not wh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Webhook '{webhook_id}' not found.")
    deliveries, total = webhook_service.list_deliveries(
        db, webhook_id=webhook_id, tenant_id=tenant_id, skip=skip, limit=limit
    )
    return DeliveryListResponse(total=total, deliveries=[_format_delivery(d) for d in deliveries])


@router.post("/deliveries/{delivery_id}/retry", response_model=DeliveryOut)
def retry_delivery_endpoint(
    delivery_id: str,
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    db: Session = Depends(get_db),
):
    """Retry a failed or pending webhook delivery."""
    try:
        updated = webhook_service.retry_delivery(db, delivery_id)
        return _format_delivery(updated)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/deliveries/process")
@router.post("/deliveries/dispatch")
def dispatch_deliveries_endpoint(
    max_batch: int = Query(50, ge=1, le=200, description="Maximum pending deliveries to process"),
    current_user: UserRecord = Depends(require_permission(PermissionEnum.WEBHOOKS_MANAGE)),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Trigger processing of pending and retrying webhook deliveries in outbox runner."""
    result = webhook_service.dispatch_pending_deliveries(db, max_batch=max_batch, tenant_id=tenant_id)
    return {"status": "success", **result}
