"""Unit tests for Continuous Risk Refresh Service (FR-23).

Covers:
- trigger_risk_refresh portfolio-level.
- trigger_risk_refresh asset-level.
- Refresh history and trends.
- Cooldown duplicate prevention.
- Latest assessment flag updates.
- Error handling / simulation failure isolation (preserves previous assessment).
"""

from unittest.mock import patch
import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, init_db
from backend.app.models import Assessment, AssetRecord, VulnerabilityRecord, RiskRefreshRecord
from backend.app.services.risk_refresh_service import (
    trigger_risk_refresh,
    get_latest_assessment,
    get_refresh_history,
    get_risk_trends,
    get_refresh_status,
)


@pytest.fixture
def db_session():
    init_db()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_trigger_portfolio_risk_refresh(db_session: Session):
    """Verify triggering portfolio-level risk refresh recalculates metrics and updates latest flag."""
    res = trigger_risk_refresh(
        db=db_session,
        scope="portfolio",
        reason="manual",
        force=True,
        custom_lef=0.25,
        custom_lm_mean=300000.0,
    )
    assert res["status"] == "success"
    assert res["scope"] == "portfolio"
    assert "refresh_id" in res
    assert "assessment" in res
    new_assess = res["assessment"]
    assert new_assess["eal"] > 0
    assert new_assess["var_95"] > 0
    assert new_assess["cvar_95"] > 0
    assert new_assess["is_latest"] is True

    # Check latest assessment retrieval
    latest = get_latest_assessment(db_session)
    assert latest["id"] == new_assess["id"]
    assert latest["is_latest"] is True


def test_trigger_asset_level_risk_refresh(db_session: Session):
    """Verify triggering asset-level risk refresh based on asset and linked vulnerabilities."""
    # Ensure asset AST-101 exists
    asset = db_session.query(AssetRecord).filter(AssetRecord.asset_id == "AST-101").first()
    if not asset:
        asset = AssetRecord(
            asset_id="AST-101",
            asset_type="Server",
            criticality="Critical",
            asset_value_inr=1000000.0,
            internet_exposed=True,
            is_current=True,
            source="UnitTest",
            source_date=datetime.now(timezone.utc),
            data_label="user_provided",
            dataset_id=1,
        )
        db_session.add(asset)
        db_session.commit()

    res = trigger_risk_refresh(
        db=db_session,
        scope="asset",
        asset_id="AST-101",
        reason="new_vulnerability",
        force=True,
    )
    assert res["status"] == "success"
    assert res["scope"] == "asset"
    assert res["asset_id"] == "AST-101"
    assert res["assessment"]["asset_id"] == "AST-101"


def test_duplicate_refresh_cooldown(db_session: Session):
    """Verify identical refresh within cooldown window is skipped without duplicate execution."""
    res1 = trigger_risk_refresh(
        db=db_session,
        scope="portfolio",
        reason="scheduled_test_cooldown",
        force=True,
    )
    assert res1["status"] == "success"

    # Second call without force within cooldown
    res2 = trigger_risk_refresh(
        db=db_session,
        scope="portfolio",
        reason="scheduled_test_cooldown",
        force=False,
    )
    assert res2["status"] == "skipped"
    assert "cooldown" in res2["message"].lower()


def test_refresh_history_and_trends(db_session: Session):
    """Verify retrieving execution history and historical trends."""
    history = get_refresh_history(db_session, limit=10)
    assert isinstance(history, list)
    assert len(history) >= 1
    first = history[0]
    assert "refresh_id" in first
    assert "previous_metrics" in first
    assert "updated_metrics" in first

    trends = get_risk_trends(db_session, limit=10)
    assert isinstance(trends, list)
    assert len(trends) >= 1

    status = get_refresh_status(db_session)
    assert status["status"] == "ready"
    assert status["total_refreshes"] >= 1


def test_failed_simulation_preserves_previous_valid_assessment(db_session: Session):
    """MANDATORY REQUIREMENT: If simulation fails, prior valid assessment is preserved."""
    # Ensure there is a valid latest assessment
    initial = trigger_risk_refresh(
        db=db_session,
        scope="portfolio",
        reason="baseline_valid",
        force=True,
        custom_lef=0.2,
        custom_lm_mean=100000.0,
    )
    valid_id = initial["assessment"]["id"]

    # Mock run_monte_carlo to raise an exception
    with patch("backend.app.services.risk_refresh_service.run_monte_carlo", side_effect=ValueError("Sim error")):
        with pytest.raises(RuntimeError, match="Risk refresh simulation failed"):
            trigger_risk_refresh(
                db=db_session,
                scope="portfolio",
                reason="failure_test",
                force=True,
            )

    # Verify latest assessment is STILL the valid prior assessment!
    latest = get_latest_assessment(db_session)
    assert latest["id"] == valid_id
    assert latest["is_latest"] is True

    # Verify failed record was logged
    history = get_refresh_history(db_session, limit=5)
    failed_runs = [r for r in history if r["status"] == "failed"]
    assert len(failed_runs) >= 1

