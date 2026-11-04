"""
Pydantic schemas for the FR-27 Stress Testing Suite.
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ControlItemSchema(BaseModel):
    id: int | str = Field(..., description="Unique control ID")
    name: str = Field(..., description="Human-readable control name")
    effectiveness: float = Field(..., ge=0.0, le=1.0, description="Control effectiveness (0.0 to 1.0)")
    cost: float | None = Field(None, ge=0.0, description="Annualized cost ($)")
    target: str | None = Field("frequency", description="Risk parameter targeted: frequency | severity | both")

    model_config = {"from_attributes": True}


class ScenarioConfigSchema(BaseModel):
    scenario_type: str = Field(
        ...,
        description=(
            "Scenario identifier: increased_threat_frequency | reduced_control_effectiveness | "
            "increased_loss_severity | combined_stress | control_failure | custom"
        ),
    )
    name: str | None = Field(None, description="Optional custom display title")
    description: str | None = Field(None, description="Optional descriptive rationale")
    frequency_multiplier: float | None = Field(None, gt=0, description="Threat event frequency multiplier")
    effectiveness_multiplier: float | None = Field(
        None, ge=0.0, le=1.0, description="Control effectiveness scaling factor (0.0 to 1.0)"
    )
    severity_multiplier: float | None = Field(None, gt=0, description="Loss severity (LM mean) multiplier")
    failed_control_ids: list[int | str] | None = Field(
        None, description="List of control IDs that fail or are disabled"
    )


class StressTestRunRequest(BaseModel):
    assessment_id: int | None = Field(
        None, description="Optional historical Assessment ID to load baseline inputs from"
    )
    lef: float | None = Field(None, ge=0.0, le=1.0, description="Baseline Loss Event Frequency")
    lm_mean: float | None = Field(None, gt=0, description="Baseline mean loss magnitude ($)")
    lm_std: float | None = Field(1.0, ge=0.0, description="Baseline lognormal sigma (spread)")
    controls: list[ControlItemSchema] | None = Field(
        None, description="Optional list of active baseline security controls"
    )
    scenarios: list[ScenarioConfigSchema] | None = Field(
        None, description="Scenarios to run. If omitted, default 5 PRD stress scenarios are executed"
    )
    iterations: int = Field(10_000, ge=100, le=100_000, description="Monte Carlo simulation iterations")
    seed: int | None = Field(42, description="Random seed for reproducible results")


class RiskMetricsSchema(BaseModel):
    eal: float = Field(..., description="Expected Annual Loss ($)")
    var_95: float = Field(..., description="Value at Risk 95% ($)")
    cvar_95: float = Field(..., description="Conditional Value at Risk 95% ($)")
    effective_lef: float | None = Field(None, description="Effective annual event probability")
    effective_lm_mean: float | None = Field(None, description="Effective mean loss per event ($)")
    nominal_lef: float | None = None
    nominal_lm_mean: float | None = None
    iterations: int | None = None
    seed: int | None = None


class MetricChangesSchema(BaseModel):
    delta_eal: float | None = None
    delta_var_95: float | None = None
    delta_cvar_95: float | None = None
    pct_change_eal: float | None = None
    pct_change_var_95: float | None = None
    pct_change_cvar_95: float | None = None


class ScenarioResultSchema(BaseModel):
    scenario_type: str
    name: str
    description: str
    applied_parameters: dict[str, Any]
    stressed_metrics: RiskMetricsSchema
    absolute_changes: MetricChangesSchema
    percentage_changes: MetricChangesSchema
    warnings: list[str] = []


class StressSummarySchema(BaseModel):
    baseline_eal: float
    worst_case_scenario: dict[str, Any] | None = None
    max_eal_increase: float = 0.0
    max_cvar_increase: float = 0.0
    total_scenarios_evaluated: int = 0


class StressTestRunResponse(BaseModel):
    baseline_metrics: RiskMetricsSchema
    scenarios: list[ScenarioResultSchema]
    summary: StressSummarySchema
    warnings: list[str] = []

