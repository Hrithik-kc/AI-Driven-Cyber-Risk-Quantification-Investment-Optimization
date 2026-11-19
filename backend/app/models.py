"""ORM models — Assessment, Control, Dataset, Asset, Vulnerability, IncidentAssumption,
BusinessService, DowntimeAssumption, Recommendation, and FrameworkMapping tables.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


class Assessment(Base):
    """Stores a historical risk assessment snapshot."""

    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    lef: Mapped[float] = mapped_column(Float, nullable=False)
    lm_mean: Mapped[float] = mapped_column(Float, nullable=False)
    lm_std: Mapped[float] = mapped_column(Float, nullable=False)
    eal: Mapped[float] = mapped_column(Float, nullable=False)
    var_95: Mapped[float] = mapped_column(Float, nullable=False)
    cvar_95: Mapped[float] = mapped_column(Float, nullable=False)
    asset_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    refresh_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)


class Control(Base):
    """A security control that can be selected by the optimizer."""

    __tablename__ = "controls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    effectiveness: Mapped[float] = mapped_column(Float, nullable=False)


class Dataset(Base):
    """Audit and provenance record for an imported dataset (FR-04)."""

    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    dataset_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    dataset_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)  # observed | user_provided | synthetic | predicted
    imported_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_path: Mapped[str] = mapped_column(String(500), nullable=False)
    rows_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_accepted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)  # accepted | accepted_with_warnings | rejected | duplicate_dataset
    validation_summary: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    superseded_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=True)

    def get_summary(self) -> dict[str, Any]:
        try:
            return json.loads(self.validation_summary)
        except Exception:
            return {}

    def set_summary(self, summary: dict[str, Any]) -> None:
        self.validation_summary = json.dumps(summary)


class AssetRecord(Base):
    """Normalized organizational asset record (FR-06)."""

    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    asset_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False)
    criticality: Mapped[str] = mapped_column(String(30), nullable=False)
    asset_value_inr: Mapped[float] = mapped_column(Float, nullable=False)
    internet_exposed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner: Mapped[str | None] = mapped_column(String(100), nullable=True)
    service_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)
    dataset_id: Mapped[int] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=False, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class VulnerabilityRecord(Base):
    """Normalized vulnerability finding (FR-05)."""

    __tablename__ = "vulnerabilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    cve_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    asset_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    cvss_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    known_exploited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # open | in_progress | mitigated | resolved | accepted
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)
    dataset_id: Mapped[int] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=False, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class IncidentAssumptionRecord(Base):
    """Normalized scenario incident assumption (Section 6)."""

    __tablename__ = "incident_assumptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    scenario_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_frequency_per_year: Mapped[float] = mapped_column(Float, nullable=False)
    loss_magnitude_inr: Mapped[float] = mapped_column(Float, nullable=False)
    source_or_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)
    dataset_id: Mapped[int] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=False, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class BusinessServiceRecord(Base):
    """Normalized organizational business service record (FR-25, Section 5.6)."""

    __tablename__ = "business_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    service_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    criticality: Mapped[str] = mapped_column(String(30), nullable=False)
    owner: Mapped[str | None] = mapped_column(String(100), nullable=True)
    dependencies: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)
    dataset_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=True, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class DowntimeAssumptionRecord(Base):
    """Operational downtime assumptions and business disruption cost (FR-25)."""

    __tablename__ = "downtime_assumptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    scenario_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    service_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    asset_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    outage_duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    downtime_cost_per_hour_inr: Mapped[float] = mapped_column(Float, nullable=False)
    included_cost_categories: Mapped[str | None] = mapped_column(String(255), nullable=True)
    already_in_loss_magnitude: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    direct_loss_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    data_label: Mapped[str] = mapped_column(String(30), nullable=False)
    dataset_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=True, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)



class RecommendationRecord(Base):
    """Actionable remediation recommendation (FR-28, Section 5.9)."""

    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    recommendation_id: Mapped[str] = mapped_column(String(150), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)  # patching | control_investment | exposure_reduction | configuration
    priority: Mapped[str] = mapped_column(String(30), nullable=False)  # Critical | High | Medium | Low
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    target_cve_id: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    target_asset_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    target_service_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_control_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_risk_reduction: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(30), default="recommended", nullable=False)  # recommended | in_progress | completed | accepted_risk
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    assessment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("assessments.id"), nullable=True)


class FrameworkMappingRecord(Base):
    """Security control to NIST CSF 2.0 outcome mapping (FR-31, Section 5.11)."""

    __tablename__ = "framework_mappings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    mapping_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    framework_id: Mapped[str] = mapped_column(String(50), default="NIST_CSF_2_0", nullable=False)
    framework_control_or_outcome: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    function_id: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # GV | ID | PR | DE | RS | RC
    category_id: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    subcategory_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    control_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mapping_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(30), default="review_required", nullable=False)  # mapped | unmapped | evidence_missing | review_required
    implementation_status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)  # implemented | in_progress | planned | not_implemented
    source: Mapped[str] = mapped_column(String(100), default="SystemMapping", nullable=False)
    source_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    data_label: Mapped[str] = mapped_column(String(30), default="observed", nullable=False)
    dataset_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("datasets.id"), nullable=True, index=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class ControlMaturityRecord(Base):
    """Control maturity assessment (FR-26, Section 5.7).

    Captures implementation maturity on a 1-5 CMMI/NIST-oriented scale.
    Maturity levels are strictly kept separate from effectiveness assumptions.
    """

    __tablename__ = "control_maturity_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    assessment_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    control_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    maturity_level: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 to 5
    assessor: Mapped[str] = mapped_column(String(100), default="Internal Assessor", nullable=False)
    assessment_date: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )


class MonitoringEventRecord(Base):
    """Continuous security monitoring event (FR-21).

    Records state changes, asset additions, CVE discoveries, and data refresh events.
    """

    __tablename__ = "monitoring_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)  # critical | high | medium | low | info
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # asset | vulnerability | control | source | dataset
    entity_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(100), default="ContinuousMonitor", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )


class MonitoringAlertRecord(Base):
    """Persistent security alert generated from monitoring events (FR-21).

    Maintains lifecycle status (open, acknowledged, resolved) and prevents duplicate unresolved alerts.
    """

    __tablename__ = "monitoring_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    alert_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # critical | high | medium | low
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False, index=True)  # open | acknowledged | resolved
    fingerprint: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )


class IntegrationSourceRecord(Base):
    """Configurable security source integration entry (FR-22).

    Maintains source metadata, connectivity status, ingestion scheduling, and error history.
    Credentials and API keys are NEVER stored in plaintext.
    """

    __tablename__ = "integration_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # siem | iam | edr | cspm | asset_inventory | threat_intel | csv
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(30), default="disconnected", nullable=False)  # connected | disconnected | error | disabled
    ingestion_frequency: Mapped[str] = mapped_column(String(50), default="daily", nullable=False)
    last_ingested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_metadata: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON metadata (endpoints, env var names, options)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )


class MonitoringExecutionRecord(Base):
    """Continuous security monitoring execution run record (FR-21).

    Tracks scheduled and manual monitoring executions, counts, duration, and status.
    """

    __tablename__ = "monitoring_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    source_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)  # manual | scheduled | event
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending | running | success | partial | failed
    started_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    records_collected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )


class RiskRefreshRecord(Base):
    """Continuous risk refresh execution tracking (FR-23).

    Records what triggered risk recalculation, previous vs updated metrics,
    scope (portfolio or individual asset), and execution status.
    """

    __tablename__ = "risk_refreshes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    refresh_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    assessment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("assessments.id"), nullable=True, index=True)
    asset_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    scope: Mapped[str] = mapped_column(String(50), default="portfolio", nullable=False)  # portfolio | asset
    trigger_reason: Mapped[str] = mapped_column(String(100), nullable=False)  # new_vulnerability | updated_vulnerability | security_event | asset_change | manual | scheduled
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending | running | success | failed | skipped
    started_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    previous_eal: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_var_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_cvar_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_eal: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_var_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_cvar_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )


class ScenarioRecord(Base):
    """Stores user-defined what-if risk scenarios and parameters (FR-12).

    Persists enabled/disabled control portfolios, parameter overrides,
    and simulated financial risk deltas for reproducibility.
    """

    __tablename__ = "saved_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    scenario_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    baseline_assessment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("assessments.id"), nullable=True, index=True)
    control_ids_enabled: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    control_ids_disabled: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    parameter_overrides: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON dict
    simulation_results: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON dict
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )


class ModelDriftRecord(Base):
    """Tracks ML model feature and prediction drift evaluations over time (FR-24).

    Maintains baseline statistics vs current inference distribution metrics,
    Kolmogorov-Smirnov & PSI drift scores, and performance evaluation metrics.
    """

    __tablename__ = "model_drift_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    eval_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    feature_drift_scores: Mapped[str] = mapped_column(Text, nullable=False)  # JSON dict of per-feature PSI/KS
    prediction_drift_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    drift_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    drift_level: Mapped[str] = mapped_column(String(30), default="none", nullable=False)  # none | low | moderate | critical
    performance_metrics: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON dict of R2, MAE, RMSE if ground truth
    has_ground_truth: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="completed", nullable=False)  # completed | warning | critical
    warnings: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON list
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )


# ---------------------------------------------------------------------------
# Enterprise Models (FR-34 RBAC, FR-35 Multi-Tenancy, FR-36 Webhooks)
# ---------------------------------------------------------------------------


class UserRecord(Base):
    """User account entity for authentication and RBAC (FR-34)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="viewer", nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TokenBlocklistRecord(Base):
    """Revoked/invalidated tokens blocklist (FR-34 logout & session termination)."""

    __tablename__ = "token_blocklist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    token_type: Mapped[str] = mapped_column(String(20), default="access", nullable=False)
    user_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reason: Mapped[str | None] = mapped_column(String(100), nullable=True)


class TenantRecord(Base):
    """Tenant organization entity for multi-tenancy isolation (FR-35)."""

    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)  # active | suspended | archived
    tier: Mapped[str] = mapped_column(String(50), default="standard", nullable=False)
    settings: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON settings
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )


class TenantMembershipRecord(Base):
    """Association of users to tenants with tenant-scoped roles (FR-35)."""

    __tablename__ = "tenant_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    membership_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    tenant_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    tenant_role: Mapped[str] = mapped_column(String(50), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )


class WebhookRecord(Base):
    """Webhook subscription endpoint registration (FR-36)."""

    __tablename__ = "webhooks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    webhook_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    target_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    secret: Mapped[str] = mapped_column(String(255), nullable=False)  # stored securely, NEVER in API responses
    events: Mapped[str] = mapped_column(Text, nullable=False)  # JSON list
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    retry_limit: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class WebhookEventRecord(Base):
    """Emitted business event record queued for dispatch (FR-36)."""

    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)  # JSON payload
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending | processed | failed
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )


class WebhookDeliveryRecord(Base):
    """Webhook HTTP delivery attempt log and retry outbox tracking (FR-36)."""

    __tablename__ = "webhook_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    delivery_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    webhook_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(100), default="default", nullable=False, index=True)
    target_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    request_headers: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending | success | failed | retrying
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
