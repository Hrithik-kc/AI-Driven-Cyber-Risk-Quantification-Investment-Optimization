"""Health check and operational readiness routes."""

from __future__ import annotations

import time
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.api.deps import require_role
from backend.app.core.rbac import RoleEnum
from backend.app.database import get_db
from backend.app.models import UserRecord
from backend.app.services.system_health_service import check_system_health

router = APIRouter(tags=["Health & Diagnostics"])


@router.get("/health")
@router.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Liveness and readiness probe verifying application runtime and database connectivity."""
    start = time.perf_counter()
    try:
        # Check database connectivity with lightweight ping
        db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - start) * 1000, 2)
        db_status = "connected"
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connectivity check failed: {type(exc).__name__}",
        )

    return {
        "status": "healthy",
        "service": "Cyber Risk Quantification API",
        "version": "0.1.0",
        "database": db_status,
        "database_latency_ms": db_latency_ms,
        "timestamp": time.time(),
    }


@router.get("/api/v1/admin/system-health")
@router.get("/api/admin/system-health")
def get_admin_system_health(
    current_user: UserRecord = Depends(require_role(RoleEnum.SUPER_ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Operational system health check for Super Admin portal.

    Protected by SUPER_ADMIN role authorization.
    Returns real process state, database connectivity metrics, and worker/queue telemetry.
    """
    return check_system_health(db)

