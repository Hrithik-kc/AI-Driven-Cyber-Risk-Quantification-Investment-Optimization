"""FastAPI entry point."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure repository root is on sys.path so 'backend.app...' imports resolve
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db, init_db
from backend.app.models import Assessment, Control
from backend.app.engine.math_engine import run_monte_carlo, optimize_investments
from backend.app.api.routes.risk import router as ml_router
from backend.app.api.routes.reports import router as reports_router
from backend.app.api.routes.data_upload import router as data_upload_router
from backend.app.api.routes.stress_tests import router as stress_router


# ---------------------------------------------------------------------------
# Pydantic request / response schemas
# ---------------------------------------------------------------------------

class AssessRequest(BaseModel):
    lef: float = Field(..., ge=0.0, le=1.0, description="Loss Event Frequency")
    lm_mean: float = Field(..., gt=0, description="Loss Magnitude mean ($)")
    lm_std: float = Field(..., ge=0, description="Loss Magnitude std dev (lognormal σ)")


class AssessResponse(BaseModel):
    eal: float
    var_95: float
    cvar_95: float
    iterations: int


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
    """Startup: create DB tables.  Shutdown: nothing special."""
    init_db()
    _seed_controls_if_empty()
    yield


app = FastAPI(
    title="Cyber Risk Quantification API",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow the React dev server (Vite) to talk to us
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ml_router)
app.include_router(reports_router)
app.include_router(data_upload_router)
app.include_router(stress_router)


# ---------------------------------------------------------------------------
# Seed helper (runs once on first boot)
# ---------------------------------------------------------------------------

def _seed_controls_if_empty() -> None:
    """Insert default controls if the table is empty."""
    from backend.app.database import SessionLocal

    db = SessionLocal()
    try:
        if db.query(Control).count() == 0:
            defaults = [
                Control(name="WAF", cost=15_000, effectiveness=0.30),
                Control(name="EDR", cost=25_000, effectiveness=0.25),
                Control(name="MFA Rollout", cost=10_000, effectiveness=0.20),
                Control(name="Patch Management", cost=8_000, effectiveness=0.15),
                Control(name="Security Awareness Training", cost=5_000, effectiveness=0.10),
            ]
            db.add_all(defaults)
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
        ],
    }


@app.post("/api/assess", response_model=AssessResponse)
def assess_risk(req: AssessRequest, db: Session = Depends(get_db)):
    """Run Monte Carlo simulation and persist the result."""
    result = run_monte_carlo(lef=req.lef, lm_mean=req.lm_mean, lm_std=req.lm_std)

    # Persist the assessment
    assessment = Assessment(
        lef=req.lef,
        lm_mean=req.lm_mean,
        lm_std=req.lm_std,
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
    )
    db.add(assessment)
    db.commit()

    return AssessResponse(
        eal=result["eal"],
        var_95=result["var_95"],
        cvar_95=result["cvar_95"],
        iterations=result["iterations"],
    )


@app.post("/api/optimize", response_model=OptimizeResponse)
def optimize(req: OptimizeRequest, db: Session = Depends(get_db)):
    """Run budget-constrained optimization against stored controls to minimize residual EAL."""
    # Fetch the latest assessment as baseline reference if not overridden
    latest: Assessment | None = (
        db.query(Assessment).order_by(Assessment.id.desc()).first()
    )
    if latest is None and req.baseline_eal is None:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="No assessment found and no baseline_eal provided. Run /api/assess first.",
        )

    baseline_eal = req.baseline_eal if req.baseline_eal is not None else latest.eal
    baseline_var = latest.var_95 if latest is not None else None
    baseline_cvar = latest.cvar_95 if latest is not None else None

    # Fetch all controls from DB
    controls_db = db.query(Control).all()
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
        return OptimizeResponse(**result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        from fastapi import HTTPException
        raise HTTPException(
            status_code=500,
            detail=f"Optimization failed: {type(e).__name__}: {str(e)}",
        )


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
