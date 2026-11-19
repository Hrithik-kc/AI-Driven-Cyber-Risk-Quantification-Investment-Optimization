"""Security, Reliability, and Boundary Hardening Tests.

Verifies:
1. HTTP Security Headers (nosniff, DENY, HSTS, XSS, Referrer, Permissions)
2. CORS policy restrictions and origin reflection
3. Maximum request payload size limit (413 Payload Too Large)
4. Health check endpoint diagnostics (Liveness & Readiness)
5. Single-tenant API Key authentication guard (secrets.compare_digest)
6. Upload filename sanitization & path traversal mitigation
7. Database session exception rollback guarantee
8. Monte Carlo numerical boundary conditions (iterations <= 0, lef == 0, lm_std == 0)
9. ML drift stability under zero-variance features and arbitrary discrete categories
10. Monitoring execution concurrency & duplicate run prevention
"""

from __future__ import annotations

import os
import pytest
import numpy as np
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.database import SessionLocal, get_db
from backend.app.api.deps import verify_api_key
from backend.app.ingestion.dedup import sanitize_upload_filename
from backend.app.engine.math_engine import run_monte_carlo
from backend.app.engine.ml_drift import calculate_psi, calculate_ks_test
from backend.app.services.monitoring_service import start_monitoring_run
from backend.app.models import MonitoringExecutionRecord, IntegrationSourceRecord

client = TestClient(app)


# ---------------------------------------------------------------------------
# 1. HTTP Security Headers Tests
# ---------------------------------------------------------------------------

def test_security_headers_present_on_endpoints():
    """Verify standard defense-in-depth security headers on API responses."""
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("X-XSS-Protection") == "1; mode=block"
    assert "max-age=31536000" in resp.headers.get("Strict-Transport-Security", "")
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "geolocation=()" in resp.headers.get("Permissions-Policy", "")


# ---------------------------------------------------------------------------
# 2. CORS Policy Verification
# ---------------------------------------------------------------------------

def test_cors_headers_with_allowed_origin():
    """Verify CORS headers reflect allowed origins and allow credentials securely."""
    origin = "http://localhost:3000"
    resp = client.options(
        "/api/assess",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == origin
    assert resp.headers.get("access-control-allow-credentials") == "true"


# ---------------------------------------------------------------------------
# 3. Payload Size Limit Enforcement
# ---------------------------------------------------------------------------

def test_payload_size_limit_rejection():
    """Verify that requests exceeding MAX_REQUEST_SIZE_BYTES are rejected with HTTP 413."""
    oversized_length = 60 * 1024 * 1024  # 60MB (exceeds default 50MB)
    resp = client.post(
        "/api/assess",
        headers={"Content-Length": str(oversized_length)},
        content=b"test",
    )
    assert resp.status_code == 413
    assert "exceeds maximum allowed size" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# 4. Health Check Endpoint Diagnostics
# ---------------------------------------------------------------------------

def test_health_check_endpoint():
    """Verify /health and /api/health report database connectivity and latency."""
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert "database_latency_ms" in data
    assert data["database_latency_ms"] >= 0.0

    # Verify alias
    alias_resp = client.get("/api/health")
    assert alias_resp.status_code == 200
    assert alias_resp.json()["status"] == "healthy"


# ---------------------------------------------------------------------------
# 5. API Key Authentication Guard Tests
# ---------------------------------------------------------------------------

def test_api_key_auth_dev_mode():
    """When API_KEY is not configured, authentication is transparent."""
    os.environ.pop("API_KEY", None)
    os.environ.pop("CYBER_RISK_API_KEY", None)
    assert verify_api_key(header_key=None, authorization=None) is True


def test_api_key_auth_enforced_success(monkeypatch):
    """When API_KEY is configured, valid keys succeed via header or bearer."""
    monkeypatch.setenv("API_KEY", "secure-audit-token-987")

    # Via X-API-Key
    assert verify_api_key(header_key="secure-audit-token-987") is True

    # Via Authorization: Bearer
    assert verify_api_key(authorization="Bearer secure-audit-token-987") is True


def test_api_key_auth_enforced_failure(monkeypatch):
    """When API_KEY is configured, invalid or missing keys raise 401."""
    monkeypatch.setenv("API_KEY", "secure-audit-token-987")

    with pytest.raises(HTTPException) as exc_missing:
        verify_api_key(header_key=None, authorization=None)
    assert exc_missing.value.status_code == 401

    with pytest.raises(HTTPException) as exc_invalid:
        verify_api_key(header_key="wrong-key-value")
    assert exc_invalid.value.status_code == 401


# ---------------------------------------------------------------------------
# 6. Filename Sanitization & Path Traversal Mitigation
# ---------------------------------------------------------------------------

def test_filename_sanitization_traversal():
    """Verify directory traversal payloads and null bytes are stripped."""
    assert sanitize_upload_filename("../../../etc/passwd") == "passwd.csv"
    assert sanitize_upload_filename("..\\..\\windows\\system32\\calc.exe") == "calc.exe.csv"
    assert sanitize_upload_filename("test\x00null.csv") == "testnull.csv"
    assert sanitize_upload_filename(".....") == "upload.csv"
    assert sanitize_upload_filename("") == "upload.csv"
    assert sanitize_upload_filename("legitimate_inventory.csv") == "legitimate_inventory.csv"


# ---------------------------------------------------------------------------
# 7. Database Session Rollback Guarantee
# ---------------------------------------------------------------------------

def test_db_session_rollback_on_exception():
    """Verify get_db rolls back the active transaction when an unhandled exception occurs."""
    gen = get_db()
    db: Session = next(gen)

    # Insert a dummy control in uncommitted transaction
    from backend.app.models import Control
    ctrl = Control(name="Temporary Rollback Test Control", cost=99999, effectiveness=0.01)
    db.add(ctrl)

    # Simulate an exception in route handler
    with pytest.raises(RuntimeError):
        try:
            raise RuntimeError("Simulated unhandled route failure")
        except Exception as exc:
            gen.throw(exc)


    # In a fresh session, verify the uncommitted control does NOT exist
    verify_db = SessionLocal()
    try:
        found = verify_db.query(Control).filter(Control.name == "Temporary Rollback Test Control").first()
        assert found is None
    finally:
        verify_db.close()


# ---------------------------------------------------------------------------
# 8. Mathematical & Monte Carlo Numerical Edge Cases
# ---------------------------------------------------------------------------

def test_monte_carlo_iterations_validation():
    """Verify non-positive iterations raise ValueError."""
    with pytest.raises(ValueError, match="Iterations must be > 0"):
        run_monte_carlo(lef=0.1, lm_mean=10000.0, lm_std=1.0, iterations=0)

    with pytest.raises(ValueError, match="Iterations must be > 0"):
        run_monte_carlo(lef=0.1, lm_mean=10000.0, lm_std=1.0, iterations=-500)


def test_monte_carlo_zero_frequency():
    """Verify LEF = 0.0 results in exactly zero loss metrics without NaN."""
    res = run_monte_carlo(lef=0.0, lm_mean=100000.0, lm_std=1.0, iterations=1000)
    assert res["eal"] == 0.0
    assert res["var_95"] == 0.0
    assert res["cvar_95"] == 0.0
    assert np.all(res["annual_losses"] == 0.0)


def test_monte_carlo_zero_std_deterministic():
    """Verify lm_std = 0.0 produces constant loss magnitude for all events."""
    res = run_monte_carlo(lef=1.0, lm_mean=50000.0, lm_std=0.0, iterations=1000, seed=42)
    assert res["eal"] == 50000.0
    assert res["var_95"] == 50000.0
    assert res["cvar_95"] == 50000.0


# ---------------------------------------------------------------------------
# 9. ML Drift Boundary & Discrete Category Tests
# ---------------------------------------------------------------------------

def test_ml_drift_constant_feature_handling():
    """Verify calculate_psi does not divide by zero on constant expected features."""
    expected = [5.0] * 100
    actual = [5.0] * 50 + [15.0] * 50

    psi, bins = calculate_psi(expected, actual, num_bins=5)
    assert isinstance(psi, float)
    assert psi > 0.0  # Drift detected cleanly without error
    assert len(bins) > 0


def test_ml_drift_arbitrary_discrete_categories():
    """Verify discrete features with non-0/1 values (e.g. status codes) calculate properly."""
    expected = [10.0] * 50 + [20.0] * 50
    actual = [10.0] * 80 + [20.0] * 20

    psi, bins = calculate_psi(expected, actual)
    assert isinstance(psi, float)
    assert psi > 0.0
    assert any("10" in b["bin_label"] for b in bins)
    assert any("20" in b["bin_label"] for b in bins)


def test_ml_ks_test_identical_distributions():
    """Verify identical distributions result in p_value = 1.0 and no drift."""
    vals = [1.0, 2.0, 3.0, 4.0, 5.0] * 20
    res = calculate_ks_test(vals, vals)
    assert res["ks_statistic"] == 0.0
    assert res["p_value"] == 1.0
    assert res["is_drift_detected"] is False


# ---------------------------------------------------------------------------
# 10. Monitoring Concurrency & Duplicate Run Guard
# ---------------------------------------------------------------------------

def test_monitoring_concurrent_execution_guard():
    """Verify that attempting a duplicate run on an active source returns in_progress status."""
    db = SessionLocal()
    try:
        # Ensure at least one enabled source exists
        source = db.query(IntegrationSourceRecord).first()
        if not source:
            source = IntegrationSourceRecord(
                source_id="SRC-HARDENING-TEST",
                name="Hardening Test Source",
                source_type="siem",
                enabled=True,
            )
            db.add(source)
            db.commit()

        # Mark an execution as running
        from datetime import datetime, timezone
        exec_rec = MonitoringExecutionRecord(
            run_id="RUN-ACTIVE-TEST-123",
            source_id=source.source_id,
            trigger_type="manual",
            status="running",
            started_at=datetime.now(timezone.utc),
            records_collected=0,
            records_processed=0,
            records_rejected=0,
        )
        db.add(exec_rec)
        db.commit()

        # Trigger monitoring for this source - should be guarded
        guard_res = start_monitoring_run(db=db, source_id=source.source_id)
        assert guard_res["status"] == "in_progress"
        assert "already actively executing" in guard_res["message"]

        # Clean up test record
        db.delete(exec_rec)
        db.commit()
    finally:
        db.close()
