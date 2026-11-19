"""Add saved_scenarios and model_drift_evaluations tables (FR-12 & FR-24).

Revision ID: 004_scenarios_ml_drift
Revises: 003_monitoring_risk_refresh_execution
Create Date: 2026-11-09

"""
from alembic import op
import sqlalchemy as sa


revision = "004_scenarios_ml_drift"
down_revision = "003_monitoring_risk_refresh_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. saved_scenarios
    op.create_table(
        "saved_scenarios",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("scenario_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("baseline_assessment_id", sa.Integer(), sa.ForeignKey("assessments.id"), nullable=True),
        sa.Column("control_ids_enabled", sa.Text(), nullable=False, default="[]"),
        sa.Column("control_ids_disabled", sa.Text(), nullable=False, default="[]"),
        sa.Column("parameter_overrides", sa.Text(), nullable=False, default="{}"),
        sa.Column("simulation_results", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_saved_scenarios_scenario_id", "saved_scenarios", ["scenario_id"])
    op.create_index("ix_saved_scenarios_baseline_assessment_id", "saved_scenarios", ["baseline_assessment_id"])
    op.create_index("ix_saved_scenarios_created_at", "saved_scenarios", ["created_at"])

    # 2. model_drift_evaluations
    op.create_table(
        "model_drift_evaluations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("eval_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("model_version", sa.String(length=50), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("feature_drift_scores", sa.Text(), nullable=False),
        sa.Column("prediction_drift_score", sa.Float(), nullable=False, default=0.0),
        sa.Column("drift_detected", sa.Boolean(), nullable=False, default=False),
        sa.Column("drift_level", sa.String(length=30), nullable=False, default="none"),
        sa.Column("performance_metrics", sa.Text(), nullable=True),
        sa.Column("has_ground_truth", sa.Boolean(), nullable=False, default=False),
        sa.Column("status", sa.String(length=30), nullable=False, default="completed"),
        sa.Column("warnings", sa.Text(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_model_drift_evaluations_eval_id", "model_drift_evaluations", ["eval_id"])
    op.create_index("ix_model_drift_evaluations_model_version", "model_drift_evaluations", ["model_version"])
    op.create_index("ix_model_drift_evaluations_drift_detected", "model_drift_evaluations", ["drift_detected"])
    op.create_index("ix_model_drift_evaluations_evaluated_at", "model_drift_evaluations", ["evaluated_at"])


def downgrade() -> None:
    op.drop_table("model_drift_evaluations")
    op.drop_table("saved_scenarios")

