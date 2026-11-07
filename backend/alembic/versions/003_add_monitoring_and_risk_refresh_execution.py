"""Add monitoring_executions and risk_refreshes tables, and extend assessments table.

Revision ID: 003_monitoring_risk_refresh_execution
Revises: 002_maturity_monitoring_integrations
Create Date: 2026-11-07

"""
from alembic import op
import sqlalchemy as sa


revision = "003_monitoring_risk_refresh_execution"
down_revision = "002_maturity_monitoring_integrations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. monitoring_executions
    op.create_table(
        "monitoring_executions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("source_id", sa.String(length=100), nullable=True),
        sa.Column("trigger_type", sa.String(length=50), nullable=False, default="manual"),
        sa.Column("status", sa.String(length=30), nullable=False, default="pending"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("records_collected", sa.Integer(), nullable=False, default=0),
        sa.Column("records_processed", sa.Integer(), nullable=False, default=0),
        sa.Column("records_rejected", sa.Integer(), nullable=False, default=0),
        sa.Column("error_details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_monitoring_executions_run_id", "monitoring_executions", ["run_id"])
    op.create_index("ix_monitoring_executions_source_id", "monitoring_executions", ["source_id"])
    op.create_index("ix_monitoring_executions_status", "monitoring_executions", ["status"])
    op.create_index("ix_monitoring_executions_created_at", "monitoring_executions", ["created_at"])

    # 2. risk_refreshes
    op.create_table(
        "risk_refreshes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("refresh_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessments.id"), nullable=True),
        sa.Column("asset_id", sa.String(length=100), nullable=True),
        sa.Column("scope", sa.String(length=50), nullable=False, default="portfolio"),
        sa.Column("trigger_reason", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, default="pending"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("previous_eal", sa.Float(), nullable=True),
        sa.Column("previous_var_95", sa.Float(), nullable=True),
        sa.Column("previous_cvar_95", sa.Float(), nullable=True),
        sa.Column("updated_eal", sa.Float(), nullable=True),
        sa.Column("updated_var_95", sa.Float(), nullable=True),
        sa.Column("updated_cvar_95", sa.Float(), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_risk_refreshes_refresh_id", "risk_refreshes", ["refresh_id"])
    op.create_index("ix_risk_refreshes_assessment_id", "risk_refreshes", ["assessment_id"])
    op.create_index("ix_risk_refreshes_asset_id", "risk_refreshes", ["asset_id"])
    op.create_index("ix_risk_refreshes_status", "risk_refreshes", ["status"])
    op.create_index("ix_risk_refreshes_created_at", "risk_refreshes", ["created_at"])

    # 3. Add columns to assessments (if not SQLite without alter support)
    # Using batch_alter_table for SQLite compatibility
    with op.batch_alter_table("assessments") as batch_op:
        batch_op.add_column(sa.Column("asset_id", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("is_latest", sa.Boolean(), nullable=False, server_default="1"))
        batch_op.add_column(sa.Column("trigger_reason", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("refresh_id", sa.String(length=100), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("assessments") as batch_op:
        batch_op.drop_column("refresh_id")
        batch_op.drop_column("trigger_reason")
        batch_op.drop_column("is_latest")
        batch_op.drop_column("asset_id")

    op.drop_table("risk_refreshes")
    op.drop_table("monitoring_executions")

