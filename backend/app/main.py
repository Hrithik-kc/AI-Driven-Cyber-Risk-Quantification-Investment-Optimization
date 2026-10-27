"""FastAPI entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db, init_db
from backend.app.models import Assessment, Control
from backend.app.engine.math_engine import run_monte_carlo, optimize_investments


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


class ControlOut(BaseModel):
    id: int
    name: str
    cost: float
    effectiveness: float

    model_config = {"from_attributes": True}


class OptimizeResponse(BaseModel):
    status: str
    selected_controls: list[ControlOut]
    total_cost: float
    residual_cvar: float
    risk_reduction: float
    rosi: float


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
    """Run budget-constrained optimization against stored controls."""
    # Fetch the latest assessment's CVaR as the baseline
    latest: Assessment | None = (
        db.query(Assessment).order_by(Assessment.id.desc()).first()
    )
    if latest is None:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail="No assessment found. Run /api/assess first.",
        )

    baseline_cvar = latest.cvar_95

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

    result = optimize_investments(
        baseline_cvar=baseline_cvar,
        controls=controls_list,
        budget=req.budget,
    )

    return OptimizeResponse(**result)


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
