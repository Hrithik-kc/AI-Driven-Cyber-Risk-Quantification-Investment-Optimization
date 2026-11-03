"""ORM models — Assessment, Control, Dataset, Asset, Vulnerability, and IncidentAssumption tables."""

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
