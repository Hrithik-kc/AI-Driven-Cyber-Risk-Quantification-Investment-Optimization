"""Add enterprise models: users, token_blocklist, tenants, tenant_memberships, webhooks, webhook_events, webhook_deliveries (FR-34, FR-35, FR-36).

Revision ID: 005_enterprise_rbac_tenancy_webhooks
Revises: 004_scenarios_ml_drift
Create Date: 2026-11-10

"""
from alembic import op
import sqlalchemy as sa


revision = "005_enterprise_rbac_tenancy_webhooks"
down_revision = "004_scenarios_ml_drift"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. users table (FR-34)
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False, default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, default=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_users_user_id", "users", ["user_id"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_is_active", "users", ["is_active"])

    # 2. token_blocklist table (FR-34)
    op.create_table(
        "token_blocklist",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("jti", sa.String(length=100), nullable=False, unique=True),
        sa.Column("token_type", sa.String(length=20), nullable=False, default="access"),
        sa.Column("user_id", sa.String(length=100), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=False),
        sa.Column("reason", sa.String(length=100), nullable=True),
    )
    op.create_index("ix_token_blocklist_jti", "token_blocklist", ["jti"])
    op.create_index("ix_token_blocklist_user_id", "token_blocklist", ["user_id"])
    op.create_index("ix_token_blocklist_expires_at", "token_blocklist", ["expires_at"])

    # 3. tenants table (FR-35)
    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
        sa.Column("status", sa.String(length=30), nullable=False, default="active"),
        sa.Column("tier", sa.String(length=50), nullable=False, default="standard"),
        sa.Column("settings", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_tenants_tenant_id", "tenants", ["tenant_id"])
    op.create_index("ix_tenants_slug", "tenants", ["slug"])
    op.create_index("ix_tenants_status", "tenants", ["status"])

    # 4. tenant_memberships table (FR-35)
    op.create_table(
        "tenant_memberships",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("membership_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("tenant_id", sa.String(length=100), nullable=False),
        sa.Column("user_id", sa.String(length=100), nullable=False),
        sa.Column("tenant_role", sa.String(length=50), nullable=False, default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_tenant_memberships_membership_id", "tenant_memberships", ["membership_id"])
    op.create_index("ix_tenant_memberships_tenant_id", "tenant_memberships", ["tenant_id"])
    op.create_index("ix_tenant_memberships_user_id", "tenant_memberships", ["user_id"])

    # 5. webhooks table (FR-36)
    op.create_table(
        "webhooks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("webhook_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("tenant_id", sa.String(length=100), nullable=False, default="default"),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("target_url", sa.String(length=1000), nullable=False),
        sa.Column("secret", sa.String(length=255), nullable=False),
        sa.Column("events", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("retry_limit", sa.Integer(), nullable=False, default=5),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False, default=10),
        sa.Column("created_by", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("last_triggered_at", sa.DateTime(), nullable=True),
        sa.Column("failure_count", sa.Integer(), nullable=False, default=0),
    )
    op.create_index("ix_webhooks_webhook_id", "webhooks", ["webhook_id"])
    op.create_index("ix_webhooks_tenant_id", "webhooks", ["tenant_id"])
    op.create_index("ix_webhooks_is_active", "webhooks", ["is_active"])

    # 6. webhook_events table (FR-36)
    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("tenant_id", sa.String(length=100), nullable=False, default="default"),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_webhook_events_event_id", "webhook_events", ["event_id"])
    op.create_index("ix_webhook_events_tenant_id", "webhook_events", ["tenant_id"])
    op.create_index("ix_webhook_events_event_type", "webhook_events", ["event_type"])
    op.create_index("ix_webhook_events_occurred_at", "webhook_events", ["occurred_at"])
    op.create_index("ix_webhook_events_status", "webhook_events", ["status"])

    # 7. webhook_deliveries table (FR-36)
    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("delivery_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("webhook_id", sa.String(length=100), nullable=False),
        sa.Column("event_id", sa.String(length=100), nullable=False),
        sa.Column("tenant_id", sa.String(length=100), nullable=False, default="default"),
        sa.Column("target_url", sa.String(length=1000), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("request_headers", sa.Text(), nullable=True),
        sa.Column("request_body", sa.Text(), nullable=True),
        sa.Column("response_status_code", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, default=0),
        sa.Column("max_attempts", sa.Integer(), nullable=False, default=5),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=False, default=0.0),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_webhook_deliveries_delivery_id", "webhook_deliveries", ["delivery_id"])
    op.create_index("ix_webhook_deliveries_webhook_id", "webhook_deliveries", ["webhook_id"])
    op.create_index("ix_webhook_deliveries_event_id", "webhook_deliveries", ["event_id"])
    op.create_index("ix_webhook_deliveries_tenant_id", "webhook_deliveries", ["tenant_id"])
    op.create_index("ix_webhook_deliveries_status", "webhook_deliveries", ["status"])
    op.create_index("ix_webhook_deliveries_next_attempt_at", "webhook_deliveries", ["next_attempt_at"])
    op.create_index("ix_webhook_deliveries_created_at", "webhook_deliveries", ["created_at"])

    # 8. Add tenant_id to domain tables (FR-35)
    tables = [
        "assessments", "controls", "datasets", "assets", "vulnerabilities",
        "incident_assumptions", "business_services", "downtime_assumptions",
        "recommendations", "framework_mappings", "control_maturity_assessments",
        "monitoring_events", "monitoring_alerts", "integration_sources",
        "monitoring_executions", "risk_refreshes", "saved_scenarios",
        "model_drift_evaluations",
    ]
    for tbl in tables:
        try:
            op.add_column(tbl, sa.Column("tenant_id", sa.String(length=100), nullable=False, server_default="default"))
            op.create_index(f"ix_{tbl}_tenant_id", tbl, ["tenant_id"])
        except Exception:
            pass


def downgrade() -> None:
    op.drop_table("webhook_deliveries")
    op.drop_table("webhook_events")
    op.drop_table("webhooks")
    op.drop_table("tenant_memberships")
    op.drop_table("tenants")
    op.drop_table("token_blocklist")
    op.drop_table("users")

