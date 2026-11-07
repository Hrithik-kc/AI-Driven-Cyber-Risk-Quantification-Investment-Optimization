"""Database engine and session — SQLite + SQLAlchemy."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

SQLITE_URL = "sqlite:///./cyber_risk.db"

engine = create_engine(SQLITE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
    pass


def init_db() -> None:
    """Create all tables that inherit from Base (idempotent) and migrate missing columns."""
    # Import models so they register with Base.metadata before create_all.
    import backend.app.models as _models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    # Ensure added columns in assessments table exist in SQLite
    with engine.connect() as conn:
        try:
            from sqlalchemy import text
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(assessments)")).fetchall()}
            if cols:
                if "asset_id" not in cols:
                    conn.execute(text("ALTER TABLE assessments ADD COLUMN asset_id VARCHAR(100)"))
                if "is_latest" not in cols:
                    conn.execute(text("ALTER TABLE assessments ADD COLUMN is_latest BOOLEAN DEFAULT 1"))
                if "trigger_reason" not in cols:
                    conn.execute(text("ALTER TABLE assessments ADD COLUMN trigger_reason VARCHAR(100)"))
                if "refresh_id" not in cols:
                    conn.execute(text("ALTER TABLE assessments ADD COLUMN refresh_id VARCHAR(100)"))
                conn.commit()
        except Exception:
            pass


def get_db():
    """FastAPI dependency — yields a session and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

