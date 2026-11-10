"""Health check and operational readiness routes."""

from __future__ import annotations

import time
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database import get_db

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
