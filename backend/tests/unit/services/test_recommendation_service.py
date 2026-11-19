"""Unit tests for Recommendation Service layer (FR-28).

Tests generation, database persistence, filtering, and status updates.
"""

from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import (
    AssetRecord,
    VulnerabilityRecord,
    Control,
    Assessment,
    RecommendationRecord,
)
from backend.app.services.recommendation_service import (
    generate_and_save_recommendations,
    list_recommendations,
    update_recommendation_status,
)


@pytest.fixture
def in_memory_db():
    engine = create_engine("sqlite:///:memory:")
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


def test_generate_and_save_recommendations(in_memory_db):
    """Verify generating prioritized recommendations from database records."""
    now = datetime.now(timezone.utc)
    # Seed asset
    in_memory_db.add(
        AssetRecord(
            asset_id="AST-REC-1",
            asset_type="server",
            criticality="Critical",
            asset_value_inr=5000000.0,
            internet_exposed=True,
            service_id="SRV-PAYMENT",
            source="Test",
            source_date=now,
            data_label="observed",
            dataset_id=1,
        )
    )

    # Seed open critical KEV vulnerability
    in_memory_db.add(
        VulnerabilityRecord(
            cve_id="CVE-2024-TEST",
            asset_id="AST-REC-1",
            cvss_score=9.8,
            known_exploited=True,
            status="open",
            source="Test",
            source_date=now,
            data_label="observed",
            dataset_id=1,
        )
    )

    # Seed control
    in_memory_db.add(
        Control(
            name="WAF",
            cost=20000.0,
            effectiveness=0.30,
        )
    )

    # Seed assessment
    in_memory_db.add(
        Assessment(
            lef=0.4,
            lm_mean=300000.0,
            lm_std=0.2,
            eal=120000.0,
            var_95=400000.0,
            cvar_95=500000.0,
        )
    )
    in_memory_db.commit()

    res = generate_and_save_recommendations(
        db=in_memory_db,
        budget=50000.0,
        persist=True,
    )

    assert res["total_recommendations"] >= 2
    assert res["vulnerability_remediations_count"] >= 1
    assert res["control_recommendations_count"] >= 1
    assert res["priority_summary"]["Critical"] >= 1

    # Verify persistence
    saved = in_memory_db.query(RecommendationRecord).all()
    assert len(saved) >= 2


def test_list_and_update_recommendation_status(in_memory_db):
    """Verify listing with filters and updating execution status."""
    rec = RecommendationRecord(
        recommendation_id="REC-TEST-001",
        title="Patch Critical Vulnerability",
        description="Apply patch within 24h",
        action_type="patching",
        priority="Critical",
        priority_score=95.0,
        target_cve_id="CVE-TEST",
        target_asset_id="AST-101",
        execution_status="recommended",
        rationale="CVSS 9.8 on exposed server",
    )
    in_memory_db.add(rec)
    in_memory_db.commit()

    # List by priority
    recs = list_recommendations(in_memory_db, priority="Critical")
    assert len(recs) == 1
    assert recs[0]["recommendation_id"] == "REC-TEST-001"
    assert recs[0]["execution_status"] == "recommended"

    # Update status to in_progress
    update_res = update_recommendation_status(in_memory_db, "REC-TEST-001", "in_progress")
    assert update_res["new_status"] == "in_progress"

    # Verify invalid status raises ValueError
    with pytest.raises(ValueError, match="Invalid status"):
        update_recommendation_status(in_memory_db, "REC-TEST-001", "invalid_status")

    # Verify non-existent ID raises LookupError
    with pytest.raises(LookupError, match="not found"):
        update_recommendation_status(in_memory_db, "NON-EXISTENT", "completed")
