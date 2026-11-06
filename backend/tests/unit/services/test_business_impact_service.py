"""Unit tests for Business Impact Service layer (FR-25).

Tests direct calculation, database scenario/asset resolution,
service listings, and risk simulation integration.
"""

from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import (
    AssetRecord,
    BusinessServiceRecord,
    DowntimeAssumptionRecord,
    Assessment,
)
from backend.app.services.business_impact_service import (
    calculate_impact_direct,
    calculate_impact_from_db,
    get_business_services_overview,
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


def test_calculate_impact_direct_without_and_with_risk():
    """Verify direct calculation service method."""
    # Without risk integration
    res1 = calculate_impact_direct(
        outage_hours=10.0,
        hourly_cost=30000.0,
        direct_loss=50000.0,
        already_in_loss_magnitude=False,
    )
    assert res1["impact"]["gross_downtime_loss"] == 300000.0
    assert res1["impact"]["total_financial_loss"] == 350000.0
    assert "risk_integration" not in res1

    # With risk integration
    res2 = calculate_impact_direct(
        outage_hours=10.0,
        hourly_cost=30000.0,
        direct_loss=50000.0,
        already_in_loss_magnitude=False,
        integrate_risk=True,
        lef=0.3,
        base_lm_mean=100000.0,
    )
    assert "risk_integration" in res2
    assert res2["risk_integration"]["metric_changes"]["delta_eal"] > 0.0


def test_calculate_impact_from_db_scenario(in_memory_db):
    """Verify calculating downtime impact from stored database assumptions."""
    now = datetime.now(timezone.utc)
    # Seed asset
    asset = AssetRecord(
        asset_id="AST-BIA-1",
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
    in_memory_db.add(asset)

    # Seed assumption
    dt = DowntimeAssumptionRecord(
        scenario_id="SCN-BIA-01",
        service_id="SRV-PAYMENT",
        asset_id="AST-BIA-1",
        outage_duration_hours=20.0,
        downtime_cost_per_hour_inr=100000.0,
        already_in_loss_magnitude=False,
        direct_loss_inr=200000.0,
        source="BIA",
        data_label="user_provided",
    )
    in_memory_db.add(dt)
    in_memory_db.commit()

    res = calculate_impact_from_db(in_memory_db, scenario_id="SCN-BIA-01")
    assert len(res["items"]) == 1
    item = res["items"][0]
    assert item["asset_id"] == "AST-BIA-1"
    assert item["criticality"] == "Critical"
    assert item["gross_downtime_loss"] == 2000000.0
    assert item["total_financial_loss"] == 2200000.0
    assert res["aggregation"]["total_financial_loss"] == 2200000.0


def test_get_business_services_overview(in_memory_db):
    """Verify listing business services and associated asset counts."""
    now = datetime.now(timezone.utc)
    service = BusinessServiceRecord(
        service_id="SRV-FINANCE",
        name="Finance Operations",
        criticality="High",
        owner="FinTeam",
        dependencies="SRV-AUTH",
        source="Catalog",
        source_date=now,
        data_label="observed",
    )
    in_memory_db.add(service)

    asset = AssetRecord(
        asset_id="AST-FIN-1",
        asset_type="workstation",
        criticality="High",
        asset_value_inr=200000.0,
        internet_exposed=False,
        service_id="SRV-FINANCE",
        source="Test",
        source_date=now,
        data_label="observed",
        dataset_id=1,
    )
    in_memory_db.add(asset)
    in_memory_db.commit()

    overview = get_business_services_overview(in_memory_db)
    assert len(overview) == 1
    assert overview[0]["service_id"] == "SRV-FINANCE"
    assert overview[0]["associated_assets_count"] == 1
    assert overview[0]["dependencies"] == ["SRV-AUTH"]
