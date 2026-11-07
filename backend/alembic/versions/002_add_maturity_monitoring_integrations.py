"""Add control maturity, monitoring events, alerts, and integration sources tables.

Revision ID: 002_maturity_monitoring_integrations
Revises: 
Create Date: 2026-11-06

"""
from alembic import op
import sqlalchemy as sa


revision = "002_maturity_monitoring_integrations"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. control_maturity_assessments
    op.create_table(
        "control_maturity_assessments",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("assessment_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("control_id", sa.String(length=100), nullable=False),
        sa.Column("maturity_level", sa.Integer(), nullable=False),
        sa.Column("assessor", sa.String(length=100), nullable=False),
        sa.Column("assessment_date", sa.DateTime(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evidence_ref", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_control_maturity_assessment_id", "control_maturity_assessments", ["assessment_id"])
    op.create_index("ix_control_maturity_control_id", "control_maturity_assessments", ["control_id"])

    # 2. monitoring_events
    op.create_table(
        "monitoring_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_monitoring_events_event_id", "monitoring_events", ["event_id"])
    op.create_index("ix_monitoring_events_event_type", "monitoring_events", ["event_type"])
    op.create_index("ix_monitoring_events_entity_id", "monitoring_events", ["entity_id"])
    op.create_index("ix_monitoring_events_timestamp", "monitoring_events", ["timestamp"])

    # 3. monitoring_alerts
    op.create_table(
        "monitoring_alerts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("alert_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("alert_type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("fingerprint", sa.String(length=100), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(), nullable=True),
        sa.Column("acknowledged_by", sa.String(length=100), nullable=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("resolved_by", sa.String(length=100), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_monitoring_alerts_alert_id", "monitoring_alerts", ["alert_id"])
    op.create_index("ix_monitoring_alerts_entity_id", "monitoring_alerts", ["entity_id"])
    op.create_index("ix_monitoring_alerts_status", "monitoring_alerts", ["status"])
    op.create_index("ix_monitoring_alerts_fingerprint", "monitoring_alerts", ["fingerprint"])
    op.create_index("ix_monitoring_alerts_created_at", "monitoring_alerts", ["created_at"])

    # 4. integration_sources
    op.create_table(
        "integration_sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("source_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, default=True),
        sa.Column("connection_status", sa.String(length=30), nullable=False, default="disconnected"),
        sa.Column("ingestion_frequency", sa.String(length=50), nullable=False, default="daily"),
        sa.Column("last_ingested_at", sa.DateTime(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("config_metadata", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_integration_sources_source_id", "integration_sources", ["source_id"])
    op.create_index("ix_integration_sources_source_type", "integration_sources", ["source_type"])


def downgrade() -> None:
    op.drop_table("integration_sources")
    op.drop_table("monitoring_alerts")
    op.drop_table("monitoring_events")
    op.drop_table("control_maturity_assessments")

