"""FastAPI entry point."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure repository root is on sys.path so 'backend.app...' imports resolve
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

import logging
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db, init_db
from backend.app.models import Assessment, Control
from backend.app.engine.math_engine import run_monte_carlo, optimize_investments, compute_loss_exceedance_curve
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.risk import router as ml_router
from backend.app.api.routes.reports import router as reports_router
from backend.app.api.routes.data_upload import router as data_upload_router
from backend.app.api.routes.stress_tests import router as stress_router
from backend.app.api.routes.business_impact import router as business_impact_router
from backend.app.api.routes.recommendations import router as recommendations_router
from backend.app.api.routes.framework import router as framework_router
from backend.app.api.routes.maturity import router as maturity_router
from backend.app.api.routes.dashboard import router as dashboard_router
from backend.app.api.routes.methodology import router as methodology_router
from backend.app.api.routes.monitoring import router as monitoring_router
from backend.app.api.routes.sources import router as sources_router
from backend.app.api.routes.risk_refresh import router as risk_refresh_router
from backend.app.api.routes.vulnerabilities import router as vulnerabilities_router
from backend.app.api.routes.assets import router as assets_router
from backend.app.api.routes.scenarios import router as scenarios_router
from backend.app.api.routes.ml_drift import router as ml_drift_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.users import router as users_router
from backend.app.api.routes.tenants import router as tenants_router
from backend.app.api.routes.webhooks import router as webhooks_router

logger = logging.getLogger("cyber_risk.api")



# ---------------------------------------------------------------------------
# Pydantic request / response schemas
# ---------------------------------------------------------------------------

class AssessRequest(BaseModel):
    lef: float = Field(..., ge=0.0, le=1.0, description="Loss Event Frequency")
    lm_mean: float = Field(..., gt=0, description="Loss Magnitude mean ($)")
    lm_std: float = Field(..., ge=0, description="Loss Magnitude std dev (lognormal σ)")


class ExceedancePoint(BaseModel):
    loss: float
    exceedance_probability: float


class ExceedanceResponse(BaseModel):
    eal: float
    var_95: float
    cvar_95: float
    iterations: int
    curve: list[ExceedancePoint]


class AssessResponse(BaseModel):
    eal: float
    var_95: float
    cvar_95: float
    iterations: int
    curve: list[ExceedancePoint] | None = None


class OptimizeRequest(BaseModel):
    budget: float = Field(..., ge=0, description="Maximum spend ($)")
    baseline_eal: float | None = Field(None, ge=0, description="Optional override for baseline EAL")
    mandatory_controls: list[int | str] | None = Field(
        None, description="IDs of candidate controls that must be selected"
    )
    excluded_controls: list[int | str] | None = Field(
        None, description="IDs of candidate controls that must NOT be selected"
    )
    dependencies: dict[str, list[str]] | None = Field(
        None, description="Prerequisite dependencies (child_id -> list of parent_ids)"
    )


class ControlOut(BaseModel):
    id: int | str
    name: str
    cost: float
    effectiveness: float
    rationale: str | None = None

    model_config = {"from_attributes": True}


class OptimizeResponse(BaseModel):
    status: str
    is_feasible: bool = True
    selected_controls: list[ControlOut] = []
    total_cost: float
    remaining_budget: float
    baseline_eal: float
    residual_eal: float
    estimated_eal_reduction: float
    risk_reduction: float
    baseline_var: float | None = None
    residual_var: float | None = None
    var_reduction: float | None = None
    baseline_cvar: float | None = None
    residual_cvar: float | None = None
    cvar_reduction: float | None = None
    rosi: float = 0.0
    rationale: str | None = None
    infeasibility_reason: str | None = None


class AssessmentOut(BaseModel):
    id: int
    timestamp: str
    lef: float
    lm_mean: float
    lm_std: float
    eal: float
    var_95: float
    cvar_95: float

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create DB tables and ensure candidate controls catalog is seeded if empty."""
    init_db()
    _seed_controls_if_empty()
    yield


app = FastAPI(
    title="Cyber Risk Quantification API",
    version="0.1.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Security & Reliability Middleware
# ---------------------------------------------------------------------------

# Configurable CORS origins (prevent insecure wildcard with credentials)
_raw_origins = os.getenv("ALLOWED_ORIGINS", "").strip()
if _raw_origins == "*":
    _allowed_origins = ["*"]
    _allow_credentials = False
elif _raw_origins:
    _allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]
    _allow_credentials = True
else:
    # Standard development origins for Next.js and Vite
    _allowed_origins = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    _allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Enforce defense-in-depth HTTP response security headers."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


_MAX_REQUEST_SIZE = int(os.getenv("MAX_REQUEST_SIZE_BYTES", str(50 * 1024 * 1024)))  # 50 MB default


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    """Reject payloads exceeding maximum allowed size to protect against memory exhaustion."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > _MAX_REQUEST_SIZE:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Request payload exceeds maximum allowed size of {_MAX_REQUEST_SIZE} bytes."},
                )
        except ValueError:
            pass
    return await call_next(request)


app.include_router(health_router)
app.include_router(ml_router)
app.include_router(reports_router)
app.include_router(data_upload_router)
app.include_router(stress_router)
app.include_router(business_impact_router)
app.include_router(recommendations_router)
app.include_router(framework_router)
app.include_router(maturity_router)
app.include_router(dashboard_router)
app.include_router(methodology_router)
app.include_router(monitoring_router)
app.include_router(sources_router)
app.include_router(risk_refresh_router)
app.include_router(vulnerabilities_router)
app.include_router(assets_router)
app.include_router(scenarios_router)
app.include_router(ml_drift_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(tenants_router)
app.include_router(webhooks_router)



# ---------------------------------------------------------------------------
# Seed helper (runs once on first boot)
# ---------------------------------------------------------------------------

def _seed_controls_if_empty() -> None:
    """Insert default controls, services, downtime assumptions, and framework mappings if empty."""
    from backend.app.database import SessionLocal
    from backend.app.models import (
        BusinessServiceRecord,
        DowntimeAssumptionRecord,
        FrameworkMappingRecord,
    )
    from datetime import datetime, timezone

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        if db.query(Control).count() == 0:
            defaults = [
                Control(tenant_id="default", name="Immutable Cloud Backups & Instant Restore", cost=450000, effectiveness=0.35),
                Control(tenant_id="default", name="Next-Gen Web Application Firewall (WAF)", cost=350000, effectiveness=0.30),
                Control(tenant_id="default", name="EDR / XDR Sensor with Active Isolation", cost=750000, effectiveness=0.25),
                Control(tenant_id="default", name="Privileged Access Management (PAM / Zero Trust)", cost=600000, effectiveness=0.28),
                Control(tenant_id="default", name="Enterprise SIEM & 24/7 Managed SOC", cost=900000, effectiveness=0.32),
                Control(tenant_id="default", name="Adaptive Multi-Factor Authentication (FIDO2)", cost=200000, effectiveness=0.20),
                Control(tenant_id="default", name="Automated Vulnerability Patching & Orchestration", cost=180000, effectiveness=0.15),
                Control(tenant_id="default", name="Network Micro-segmentation & ZTNA", cost=500000, effectiveness=0.22),
                Control(tenant_id="default", name="Security Awareness & Phishing Simulation Training", cost=120000, effectiveness=0.10),
            ]
            db.add_all(defaults)
            db.commit()

        if db.query(BusinessServiceRecord).count() == 0:
            services = [
                BusinessServiceRecord(
                    service_id="SRV-PAYMENT",
                    name="Payment Processing Service",
                    criticality="Critical",
                    owner="FinOps",
                    dependencies="SRV-CORE-DB;SRV-AUTH",
                    source="ServiceCatalog",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                BusinessServiceRecord(
                    service_id="SRV-CORE-DB",
                    name="Core Transaction Database",
                    criticality="Critical",
                    owner="DataTeam",
                    dependencies=None,
                    source="ServiceCatalog",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                BusinessServiceRecord(
                    service_id="SRV-PORTAL",
                    name="Customer Web Portal",
                    criticality="High",
                    owner="WebEngineering",
                    dependencies="SRV-PAYMENT;SRV-AUTH",
                    source="ServiceCatalog",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                BusinessServiceRecord(
                    service_id="SRV-AUTH",
                    name="Identity & Authentication Authority",
                    criticality="Critical",
                    owner="CloudInfra",
                    dependencies="SRV-CORE-DB",
                    source="ServiceCatalog",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
            ]
            db.add_all(services)
            db.commit()

        if db.query(DowntimeAssumptionRecord).count() == 0:
            downtime = [
                DowntimeAssumptionRecord(
                    scenario_id="SCN-RANSOMWARE-01",
                    service_id="SRV-PAYMENT",
                    asset_id="AST-101",
                    outage_duration_hours=24.0,
                    downtime_cost_per_hour_inr=250000.0,
                    included_cost_categories="lost_revenue;productivity_loss",
                    already_in_loss_magnitude=False,
                    direct_loss_inr=1500000.0,
                    source="BusinessImpactAnalysis",
                    source_date=now,
                    data_label="user_provided",
                    is_current=True,
                ),
                DowntimeAssumptionRecord(
                    scenario_id="SCN-CORE-DB-DOWN",
                    service_id="SRV-CORE-DB",
                    asset_id="AST-102",
                    outage_duration_hours=48.0,
                    downtime_cost_per_hour_inr=400000.0,
                    included_cost_categories="lost_revenue;data_restoration",
                    already_in_loss_magnitude=False,
                    direct_loss_inr=3000000.0,
                    source="BusinessImpactAnalysis",
                    source_date=now,
                    data_label="user_provided",
                    is_current=True,
                ),
                DowntimeAssumptionRecord(
                    scenario_id="SCN-DDOS-01",
                    service_id="SRV-PORTAL",
                    asset_id="AST-103",
                    outage_duration_hours=12.0,
                    downtime_cost_per_hour_inr=120000.0,
                    included_cost_categories="lost_sales;brand_reputation",
                    already_in_loss_magnitude=True,
                    direct_loss_inr=200000.0,
                    source="IncidentAssumptionsBIA",
                    source_date=now,
                    data_label="user_provided",
                    is_current=True,
                ),
            ]
            db.add_all(downtime)
            db.commit()

        if db.query(FrameworkMappingRecord).count() == 0:
            mappings = [
                FrameworkMappingRecord(
                    mapping_id="MAP-001",
                    framework_id="NIST_CSF_2_0",
                    framework_control_or_outcome="PR.IR-01",
                    function_id="PR",
                    category_id="PR.IR",
                    subcategory_id="PR.IR-01",
                    control_id="1",
                    evidence_ref="EVID-WAF-01",
                    mapping_rationale="WAF protects communication network environments",
                    review_status="mapped",
                    implementation_status="implemented",
                    source="InitialSeed",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                FrameworkMappingRecord(
                    mapping_id="MAP-002",
                    framework_id="NIST_CSF_2_0",
                    framework_control_or_outcome="DE.CM-09",
                    function_id="DE",
                    category_id="DE.CM",
                    subcategory_id="DE.CM-09",
                    control_id="2",
                    evidence_ref="EVID-EDR-01",
                    mapping_rationale="EDR monitors computing hardware and software platforms",
                    review_status="mapped",
                    implementation_status="implemented",
                    source="InitialSeed",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                FrameworkMappingRecord(
                    mapping_id="MAP-003",
                    framework_id="NIST_CSF_2_0",
                    framework_control_or_outcome="PR.AA-03",
                    function_id="PR",
                    category_id="PR.AA",
                    subcategory_id="PR.AA-03",
                    control_id="3",
                    evidence_ref="EVID-MFA-01",
                    mapping_rationale="MFA authenticates users and devices",
                    review_status="mapped",
                    implementation_status="implemented",
                    source="InitialSeed",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                FrameworkMappingRecord(
                    mapping_id="MAP-004",
                    framework_id="NIST_CSF_2_0",
                    framework_control_or_outcome="PR.PS-02",
                    function_id="PR",
                    category_id="PR.PS",
                    subcategory_id="PR.PS-02",
                    control_id="4",
                    evidence_ref="EVID-PATCH-01",
                    mapping_rationale="Patch management maintains and updates software",
                    review_status="mapped",
                    implementation_status="implemented",
                    source="InitialSeed",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
                FrameworkMappingRecord(
                    mapping_id="MAP-005",
                    framework_id="NIST_CSF_2_0",
                    framework_control_or_outcome="PR.AT-01",
                    function_id="PR",
                    category_id="PR.AT",
                    subcategory_id="PR.AT-01",
                    control_id="5",
                    evidence_ref="EVID-TRAIN-01",
                    mapping_rationale="Security awareness training provided to personnel",
                    review_status="mapped",
                    implementation_status="implemented",
                    source="InitialSeed",
                    source_date=now,
                    data_label="observed",
                    is_current=True,
                ),
            ]
            db.add_all(mappings)
            db.commit()

        from backend.app.models import ControlMaturityRecord, IntegrationSourceRecord
        if db.query(ControlMaturityRecord).count() == 0:
            mat_seeds = [
                ControlMaturityRecord(
                    assessment_id="MAT-SEED-01",
                    control_id="1",
                    maturity_level=4,
                    assessor="SecOps Audit",
                    assessment_date=now,
                    notes="WAF policies quantitatively managed with weekly tuning",
                    evidence_ref="EVID-WAF-01",
                ),
                ControlMaturityRecord(
                    assessment_id="MAT-SEED-02",
                    control_id="2",
                    maturity_level=4,
                    assessor="SecOps Audit",
                    assessment_date=now,
                    notes="EDR agent coverage >98% across endpoints",
                    evidence_ref="EVID-EDR-01",
                ),
                ControlMaturityRecord(
                    assessment_id="MAT-SEED-03",
                    control_id="3",
                    maturity_level=3,
                    assessor="IAM Team",
                    assessment_date=now,
                    notes="MFA enforced for all remote and privileged access",
                    evidence_ref="EVID-MFA-01",
                ),
                ControlMaturityRecord(
                    assessment_id="MAT-SEED-04",
                    control_id="4",
                    maturity_level=3,
                    assessor="IT Ops",
                    assessment_date=now,
                    notes="Patch management process documented and SLA tracked",
                    evidence_ref="EVID-PATCH-01",
                ),
                ControlMaturityRecord(
                    assessment_id="MAT-SEED-05",
                    control_id="5",
                    maturity_level=2,
                    assessor="HR & Compliance",
                    assessment_date=now,
                    notes="Security training conducted annually",
                    evidence_ref="EVID-TRAIN-01",
                ),
            ]
            db.add_all(mat_seeds)
            db.commit()

        if db.query(IntegrationSourceRecord).count() == 0:
            sources = [
                IntegrationSourceRecord(
                    source_id="SRC-SIEM-01",
                    name="Enterprise SIEM Connector",
                    source_type="siem",
                    enabled=True,
                    connection_status="connected",
                    ingestion_frequency="hourly",
                    last_ingested_at=now,
                    last_success_at=now,
                    config_metadata='{"endpoint": "https://siem.internal:8088/services/collector", "timeout": 30}',
                ),
                IntegrationSourceRecord(
                    source_id="SRC-EDR-01",
                    name="CrowdStrike Falcon Sensor EDR",
                    source_type="edr",
                    enabled=True,
                    connection_status="connected",
                    ingestion_frequency="daily",
                    last_ingested_at=now,
                    last_success_at=now,
                    config_metadata='{"endpoint": "https://api.crowdstrike.com", "timeout": 30}',
                ),
                IntegrationSourceRecord(
                    source_id="SRC-IAM-01",
                    name="Corporate Okta IAM",
                    source_type="iam",
                    enabled=True,
                    connection_status="connected",
                    ingestion_frequency="daily",
                    last_ingested_at=now,
                    last_success_at=now,
                    config_metadata='{"endpoint": "https://corp.okta.com", "timeout": 30}',
                ),
                IntegrationSourceRecord(
                    source_id="SRC-CSPM-01",
                    name="AWS Security Hub CSPM",
                    source_type="cspm",
                    enabled=True,
                    connection_status="connected",
                    ingestion_frequency="daily",
                    last_ingested_at=now,
                    last_success_at=now,
                    config_metadata='{"endpoint": "https://securityhub.us-east-1.amazonaws.com", "timeout": 30}',
                ),
                IntegrationSourceRecord(
                    source_id="SRC-THREAT-01",
                    name="CISA KEV / NVD Feed",
                    source_type="threat_intel",
                    enabled=True,
                    connection_status="connected",
                    ingestion_frequency="daily",
                    last_ingested_at=now,
                    last_success_at=now,
                    config_metadata='{"endpoint": "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"}',
                ),
            ]
            db.add_all(sources)
            db.commit()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    """Health check & API index."""
    return {
        "status": "online",
        "service": "Cyber Risk Quantification API",
        "docs": "/docs",
        "redoc": "/redoc",
        "endpoints": [
            "/api/assess",
            "/api/optimize",
            "/api/dashboard",
            "/api/ml/predict",
            "/api/ml/predict-batch",
            "/api/ml/model-info",
            "/api/stress-tests/run",
            "/api/business-impact/calculate",
            "/api/business-impact/services",
            "/api/business-impact/summary",
            "/api/recommendations/generate",
            "/api/recommendations",
            "/api/framework/nist-csf-2",
            "/api/framework/mappings",
            "/api/framework/coverage",
            "/api/framework/gaps",
            "/api/framework/summary",
        ],
    }


@app.post("/api/assess", response_model=AssessResponse)
def assess_risk(
    req: AssessRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Run Monte Carlo simulation and persist the result."""
    result = run_monte_carlo(lef=req.lef, lm_mean=req.lm_mean, lm_std=req.lm_std)

    # Persist the assessment
    assessment = Assessment(
        tenant_id=tenant_id,
        lef=req.lef,
        lm_mean=req.lm_mean,
        lm_std=req.lm_std,
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
    )
    db.add(assessment)
    db.commit()

    # Emit webhook event
    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="assessment.completed",
            payload={
                "assessment_id": assessment.id,
                "eal": result["eal"],
                "var_95": result["var_95"],
                "cvar_95": result["cvar_95"],
            },
            tenant_id=tenant_id,
        )
    except Exception:
        pass

    curve_pts = compute_loss_exceedance_curve(result["annual_losses"])
    return AssessResponse(
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
        iterations=result["iterations"],
        curve=[ExceedancePoint(**pt) for pt in curve_pts],
    )


@app.post("/api/assess/exceedance", response_model=ExceedanceResponse)
def calculate_exceedance_curve_post(
    req: AssessRequest,
):
    """Run Monte Carlo simulation and return empirical loss exceedance curve data."""
    result = run_monte_carlo(lef=req.lef, lm_mean=req.lm_mean, lm_std=req.lm_std)
    curve_pts = compute_loss_exceedance_curve(result["annual_losses"])
    return ExceedanceResponse(
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
        iterations=result["iterations"],
        curve=[ExceedancePoint(**pt) for pt in curve_pts],
    )


@app.get("/api/assess/exceedance", response_model=ExceedanceResponse)
def get_exceedance_curve_get(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve loss exceedance curve corresponding to the latest assessment."""
    ass_q = db.query(Assessment)
    if tenant_id:
        ass_q = ass_q.filter(Assessment.tenant_id == tenant_id)
    latest = ass_q.order_by(Assessment.timestamp.desc()).first()

    if latest is None:
        return ExceedanceResponse(
            eal=0.0,
            var_95=0.0,
            cvar_95=0.0,
            iterations=0,
            curve=[],
        )

    result = run_monte_carlo(lef=latest.lef, lm_mean=latest.lm_mean, lm_std=latest.lm_std)
    curve_pts = compute_loss_exceedance_curve(result["annual_losses"])
    return ExceedanceResponse(
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
        iterations=result["iterations"],
        curve=[ExceedancePoint(**pt) for pt in curve_pts],
    )


@app.post("/api/optimize", response_model=OptimizeResponse)
def optimize(
    req: OptimizeRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Run budget-constrained optimization against stored controls to minimize residual EAL."""
    # Fetch the latest assessment as baseline reference if not overridden
    ass_q = db.query(Assessment)
    if tenant_id:
        ass_q = ass_q.filter(Assessment.tenant_id == tenant_id)
    latest: Assessment | None = ass_q.order_by(Assessment.id.desc()).first()
    if latest is None and req.baseline_eal is None:
        return OptimizeResponse(
            status="awaiting_assessment",
            is_feasible=True,
            selected_controls=[],
            total_cost=0.0,
            remaining_budget=float(req.budget),
            baseline_eal=0.0,
            residual_eal=0.0,
            estimated_eal_reduction=0.0,
            risk_reduction=0.0,
            baseline_var=0.0,
            residual_var=0.0,
            var_reduction=0.0,
            baseline_cvar=0.0,
            residual_cvar=0.0,
            cvar_reduction=0.0,
            rosi=0.0,
            rationale="No baseline risk assessment found in database. Run Monte Carlo simulation on Risk Analysis to calculate baseline EAL before portfolio optimization.",
            infeasibility_reason=None,
        )

    baseline_eal = req.baseline_eal if req.baseline_eal is not None else latest.eal
    if baseline_eal <= 0.0:
        return OptimizeResponse(
            status="zero_risk",
            is_feasible=True,
            selected_controls=[],
            total_cost=0.0,
            remaining_budget=float(req.budget),
            baseline_eal=0.0,
            residual_eal=0.0,
            estimated_eal_reduction=0.0,
            risk_reduction=0.0,
            baseline_var=0.0,
            residual_var=0.0,
            var_reduction=0.0,
            baseline_cvar=0.0,
            residual_cvar=0.0,
            cvar_reduction=0.0,
            rosi=0.0,
            rationale="Baseline risk exposure is ₹0. No security investments required.",
            infeasibility_reason=None,
        )
    baseline_var = latest.var_95 if latest is not None else None
    baseline_cvar = latest.cvar_95 if latest is not None else None

    # Fetch controls from DB for this tenant
    ctrl_q = db.query(Control)
    if tenant_id:
        ctrl_q = ctrl_q.filter(Control.tenant_id == tenant_id)
    controls_db = ctrl_q.all() or db.query(Control).all()
    controls_list: list[dict[str, Any]] = [
        {
            "id": c.id,
            "name": c.name,
            "cost": c.cost,
            "effectiveness": c.effectiveness,
        }
        for c in controls_db
    ]

    try:
        result = optimize_investments(
            baseline_eal=baseline_eal,
            controls=controls_list,
            budget=req.budget,
            mandatory_controls=req.mandatory_controls,
            excluded_controls=req.excluded_controls,
            dependencies=req.dependencies,
            baseline_var=baseline_var,
            baseline_cvar=baseline_cvar,
        )

        # Emit webhook event
        try:
            from backend.app.services.webhook_service import emit_event
            emit_event(
                db,
                event_type="optimization.completed",
                payload={
                    "budget": req.budget,
                    "total_cost": result.get("total_cost"),
                    "residual_eal": result.get("residual_eal"),
                    "selected_count": len(result.get("selected_controls", [])),
                },
                tenant_id=tenant_id,
            )
        except Exception:
            pass

        return OptimizeResponse(**result)
    except Exception as e:
        logger.error("Optimization failed: %s", e)
        raise HTTPException(
            status_code=500,
            detail="Optimization computation failed due to an internal error.",
        )



@app.get("/sources/status", tags=["integrations"])
@app.get("/api/sources/status", tags=["integrations"])
def sources_status_alias(db: Session = Depends(get_db)):
    from backend.app.api.routes.sources import get_sources_overall_health_endpoint
    return get_sources_overall_health_endpoint(db=db)


@app.post("/sources/{source_type}/refresh", tags=["integrations"])
@app.post("/api/sources/{source_type}/refresh", tags=["integrations"])
def sources_refresh_alias(source_type: str, db: Session = Depends(get_db)):
    from backend.app.api.routes.sources import refresh_sources_by_type_endpoint
    return refresh_sources_by_type_endpoint(source_type=source_type, db=db)


@app.get("/api/assess/history", response_model=list[AssessmentOut])
@app.get("/api/assessments", response_model=list[AssessmentOut])
@app.get("/api/dashboard/history", response_model=list[AssessmentOut])
@app.get("/api/dashboard", response_model=list[AssessmentOut])
def get_dashboard(db: Session = Depends(get_db)):
    """Return all historical assessments for charting."""
    assessments = db.query(Assessment).order_by(Assessment.timestamp).all()
    return [
        AssessmentOut(
            id=a.id,
            timestamp=a.timestamp.isoformat(),
            lef=a.lef,
            lm_mean=a.lm_mean,
            lm_std=a.lm_std,
            eal=a.eal,
            var_95=a.var_95,
            cvar_95=a.cvar_95,
        )
        for a in assessments
    ]
