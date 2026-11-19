"""Unit tests for Governance Service layer (FR-31).

Tests framework taxonomy retrieval, mapping creation and persistence,
coverage calculation, gap identification, and summary reports.
"""

from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import (
    FrameworkMappingRecord,
    Control,
    Assessment,
)
from backend.app.services.governance_service import (
    get_framework_taxonomy,
    list_framework_mappings,
    create_or_update_mapping,
    get_governance_coverage,
    get_governance_gaps,
    get_governance_summary,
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


def test_get_framework_taxonomy():
    """Verify taxonomy service call returns official structure."""
    tax = get_framework_taxonomy()
    assert tax["framework_id"] == "NIST_CSF_2_0"
    assert "PR" in tax["functions"]
    assert "GV" in tax["functions"]


def test_create_and_list_mapping(in_memory_db):
    """Verify creating, normalizing, and listing framework mappings in the database."""
    mapping_data = {
        "mapping_id": "MAP-SRV-TEST",
        "framework_control_or_outcome": "PR.AA-03",
        "control_id": "CTRL-MFA",
        "evidence_ref": "EVID-OKTA-01",
        "mapping_rationale": "MFA enforces strong user authentication",
        "review_status": "mapped",
        "implementation_status": "implemented",
        "source": "UnitTest",
    }

    created = create_or_update_mapping(in_memory_db, mapping_data)
    assert created["function_id"] == "PR"
    assert created["category_id"] == "PR.AA"

    # List mappings
    mappings = list_framework_mappings(in_memory_db, function_id="PR")
    assert len(mappings) == 1
    assert mappings[0]["mapping_id"] == "MAP-SRV-TEST"
    assert mappings[0]["control_id"] == "CTRL-MFA"
    assert mappings[0]["evidence_ref"] == "EVID-OKTA-01"


def test_get_governance_coverage_and_summary(in_memory_db):
    """Verify calculating coverage and generating executive governance summary."""
    now = datetime.now(timezone.utc)
    in_memory_db.add(
        FrameworkMappingRecord(
            mapping_id="MAP-TEST-1",
            framework_id="NIST_CSF_2_0",
            framework_control_or_outcome="DE.CM-09",
            function_id="DE",
            category_id="DE.CM",
            subcategory_id="DE.CM-09",
            control_id="CTRL-EDR",
            evidence_ref="EVID-EDR-01",
            mapping_rationale="EDR continuous monitoring",
            review_status="mapped",
            implementation_status="implemented",
            source="Test",
            source_date=now,
            data_label="observed",
            is_current=True,
        )
    )

    in_memory_db.add(Control(name="Unmapped Control", cost=10000.0, effectiveness=0.10))
    in_memory_db.commit()

    # Coverage
    cov = get_governance_coverage(in_memory_db)
    assert cov["total_active_mappings"] == 1
    assert cov["functions"]["DE"]["covered_outcomes"] >= 1

    # Gaps
    gaps = get_governance_gaps(in_memory_db)
    assert gaps["total_gaps_identified"] > 0
    assert gaps["unmapped_controls_count"] >= 1

    # Executive Summary
    summary = get_governance_summary(in_memory_db)
    assert summary["framework_id"] == "NIST_CSF_2_0"
    assert "DE" in summary["functions_overview"]
    assert "disclaimer" in summary
