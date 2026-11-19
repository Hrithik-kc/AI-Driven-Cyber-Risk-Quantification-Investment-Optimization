"""Database engine and session — SQLite + SQLAlchemy with PostgreSQL compatibility."""

import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_DB = (_PROJECT_ROOT / "cyber_risk.db").as_posix()
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{_DEFAULT_DB}")

# Normalize legacy postgres:// URI scheme to postgresql:// for SQLAlchemy 1.4+ / 2.0+
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

is_sqlite = DATABASE_URL.startswith("sqlite")

if is_sqlite:
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
    )


# Optionally enforce foreign key constraints in SQLite when configured
if os.getenv("ENFORCE_SQLITE_FOREIGN_KEYS", "false").lower() in ("true", "1"):
    @event.listens_for(Engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        if type(dbapi_connection).__module__.startswith("sqlite3"):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()



SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
    pass


def init_db() -> None:
    """Create all tables that inherit from Base (idempotent), migrate missing columns, and seed initial tenant/admin."""
    # Import models so they register with Base.metadata before create_all.
    import backend.app.models as _models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Ensure added columns in existing SQLite tables exist
    if is_sqlite:
        with engine.connect() as conn:
            try:
                from sqlalchemy import text
                tables_with_tenant = [
                    "assessments", "controls", "datasets", "assets", "vulnerabilities",
                    "incident_assumptions", "business_services", "downtime_assumptions",
                    "recommendations", "framework_mappings", "control_maturity_assessments",
                    "monitoring_events", "monitoring_alerts", "integration_sources",
                    "monitoring_executions", "risk_refreshes", "saved_scenarios",
                    "model_drift_evaluations",
                ]
                for tbl in tables_with_tenant:
                    cols = {row[1] for row in conn.execute(text(f"PRAGMA table_info({tbl})")).fetchall()}
                    if cols and "tenant_id" not in cols:
                        conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN tenant_id VARCHAR(100) DEFAULT 'default'"))

                cols_assessments = {row[1] for row in conn.execute(text("PRAGMA table_info(assessments)")).fetchall()}
                if cols_assessments:
                    if "asset_id" not in cols_assessments:
                        conn.execute(text("ALTER TABLE assessments ADD COLUMN asset_id VARCHAR(100)"))
                    if "is_latest" not in cols_assessments:
                        conn.execute(text("ALTER TABLE assessments ADD COLUMN is_latest BOOLEAN DEFAULT 1"))
                    if "trigger_reason" not in cols_assessments:
                        conn.execute(text("ALTER TABLE assessments ADD COLUMN trigger_reason VARCHAR(100)"))
                    if "refresh_id" not in cols_assessments:
                        conn.execute(text("ALTER TABLE assessments ADD COLUMN refresh_id VARCHAR(100)"))
                conn.commit()
            except Exception:
                pass

    # Seed default tenant and system admin account if not present
    db = SessionLocal()
    try:
        from backend.app.core.security import hash_password

        # 1. Default Tenant
        default_tenant = db.query(_models.TenantRecord).filter(
            (_models.TenantRecord.tenant_id == "default") | (_models.TenantRecord.slug == "default")
        ).first()
        if not default_tenant:
            default_tenant = _models.TenantRecord(
                tenant_id="default",
                name="Default Organization",
                slug="default",
                status="active",
                tier="enterprise",
                settings="{}",
            )
            db.add(default_tenant)
            db.flush()

        # 2. System Admin Initialization
        admin_email = os.getenv("INITIAL_ADMIN_EMAIL", "admin@cyberrisk.local").strip().lower()
        admin_pass = os.getenv("INITIAL_ADMIN_PASSWORD", "AdminPass123!")

        admin_user = db.query(_models.UserRecord).filter(
            (_models.UserRecord.email == admin_email) | (_models.UserRecord.user_id == "USR-ADMIN01")
        ).first()
        if not admin_user:
            admin_user = _models.UserRecord(
                user_id="USR-ADMIN01",
                email=admin_email,
                hashed_password=hash_password(admin_pass),
                full_name="System Administrator",
                role="super_admin",
                is_active=True,
                is_superuser=True,
            )
            db.add(admin_user)
            db.flush()
        elif os.getenv("INITIAL_ADMIN_PASSWORD"):
            admin_user.hashed_password = hash_password(admin_pass)
            admin_user.is_active = True
            admin_user.is_superuser = True

        # 3. Default Membership
        membership = db.query(_models.TenantMembershipRecord).filter(
            _models.TenantMembershipRecord.tenant_id == "default",
            _models.TenantMembershipRecord.user_id == admin_user.user_id,
        ).first()
        if not membership:
            membership = _models.TenantMembershipRecord(
                membership_id="MEM-ADMIN-DEFAULT",
                tenant_id="default",
                user_id=admin_user.user_id,
                tenant_role="admin",
                is_active=True,
            )
            db.add(membership)

        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def get_db():
    """FastAPI dependency — yields a session, automatically rolls back on exception, and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

