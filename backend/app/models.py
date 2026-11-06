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
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    lef: Mapped[float] = mapped_column(Float, nullable=False)
    lm_mean: Mapped[float] = mapped_column(Float, nullable=False)
    lm_std: Mapped[float] = mapped_column(Float, nullable=False)
    eal: Mapped[float] = mapped_column(Float, nullable=False)
    var_95: Mapped[float] = mapped_column(Float, nullable=False)
    cvar_95: Mapped[float] = mapped_column(Float, nullable=False)


class Control(Base):
    """A security control that can be selected by the optimizer."""

    __tablename__ = "controls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    cost: Mapped[float] = mapped_column(Float, nullable=False)
    effectiveness: Mapped[float] = mapped_column(Float, nullable=False)


class Dataset(Base):
    """Audit and provenance record for an imported dataset (FR-04)."""

    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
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
