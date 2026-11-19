"""Routes for Scenario Builder and What-If Analysis (FR-12).

Provides simulation of control selections and parameter overrides,
comparison against baseline risk, and persistence of what-if scenarios.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Path as PathParam, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.services.scenario_service import (
    simulate_scenario,
    save_scenario,
    list_saved_scenarios,
    get_saved_scenario,
    delete_saved_scenario,
)
from backend.app.services.stress_testing_service import execute_stress_tests

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"])


class ScenarioSimulateRequest(BaseModel):
    scenario_name: str | None = Field(None, description="Descriptive name of the what-if scenario")
    baseline_assessment_id: int | None = Field(None, description="Optional baseline assessment to compare against")
    lef: float | None = Field(None, ge=0.0, le=1.0, description="Override Loss Event Frequency")
    baseline_lef: float | None = Field(None, ge=0.0, le=1.0, description="Alias for lef")
    lm_mean: float | None = Field(None, gt=0, description="Override Loss Magnitude Mean")
    baseline_lm_mean: float | None = Field(None, gt=0, description="Alias for lm_mean")
    lm_std: float | None = Field(None, ge=0, description="Override Loss Magnitude Std")
    baseline_lm_std: float | None = Field(None, ge=0, description="Alias for lm_std")
    control_ids_enabled: list[int | str] | None = Field(None, description="IDs of controls enabled in scenario")
    selected_control_ids: list[int | str] | None = Field(None, description="Alias for control_ids_enabled")
    control_ids_disabled: list[int | str] | None = Field(None, description="IDs of controls disabled in scenario")
    controls: list[dict[str, Any]] | None = Field(None, description="Explicit control definitions")
    parameter_overrides: dict[str, Any] | None = Field(None, description="Multipliers or custom assumptions")
    budget: float | None = Field(None, ge=0.0, description="Optional investment budget constraint")
    iterations: int = Field(10_000, ge=100, le=100_000, description="Monte Carlo simulation iterations")
    seed: int = Field(42, description="Random seed for reproducibility")


class ScenarioSaveRequest(ScenarioSimulateRequest):
    name: str = Field(..., description="Unique scenario name")
    description: str | None = Field(None, description="Detailed notes on assumptions")
    scenario_id: str | None = Field(None, description="Optional explicit scenario identifier")


@router.post("/simulate")
def simulate_scenario_endpoint(
    payload: dict[str, Any] = Body(...),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Run scenario simulation (FR-12) or stress test suite (FR-27)."""
    # If stress test suite format (contains 'scenarios' list of stress types)
    if "scenarios" in payload and isinstance(payload["scenarios"], list):
        res = execute_stress_tests(
            db=db,
            assessment_id=payload.get("assessment_id"),
            lef=payload.get("lef"),
            lm_mean=payload.get("lm_mean"),
            lm_std=payload.get("lm_std"),
            controls=payload.get("controls"),
            scenarios=payload.get("scenarios"),
            iterations=payload.get("iterations", 10_000),
            seed=payload.get("seed", 42),
        )
        return res

    # Otherwise execute what-if scenario simulation
    return simulate_scenario(db=db, data=payload, tenant_id=tenant_id)


@router.post("/what-if")
def what_if_scenario_endpoint(
    req: ScenarioSimulateRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Simulate what-if control enablement and parameter overrides (FR-12)."""
    return simulate_scenario(db=db, data=req.model_dump(exclude_unset=True), tenant_id=tenant_id)


@router.post("/save", status_code=201)
def save_scenario_endpoint(
    req: ScenarioSaveRequest,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Persist a what-if scenario with simulated metrics for reproducibility."""
    try:
        return save_scenario(db=db, data=req.model_dump(exclude_unset=True), tenant_id=tenant_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("")
def list_scenarios_endpoint(
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """List all saved what-if scenarios (FR-12)."""
    return {"scenarios": list_saved_scenarios(db=db, tenant_id=tenant_id)}


@router.get("/{id}")
def get_scenario_endpoint(
    id: str = PathParam(..., description="Scenario ID or database primary key"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Retrieve saved scenario configuration and simulation outputs."""
    try:
        return get_saved_scenario(db=db, identifier=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.delete("/{id}")
def delete_scenario_endpoint(
    id: str = PathParam(..., description="Scenario ID or database primary key"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    """Delete a saved scenario."""
    try:
        return delete_saved_scenario(db=db, identifier=id, tenant_id=tenant_id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
