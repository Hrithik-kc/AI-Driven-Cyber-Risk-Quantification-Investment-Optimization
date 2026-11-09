"""Unit tests for Asset Management Service (FR-06)."""

import uuid
import pytest
from backend.app.database import SessionLocal
from backend.app.services.asset_service import (
    list_assets,
    get_asset,
    create_asset,
    update_asset,
    delete_asset,
)


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_asset_lifecycle(db_session):
    unique_id = f"AST-TEST-{uuid.uuid4().hex[:6].upper()}"

    # 1. Create
    data = {
        "asset_id": unique_id,
        "asset_type": "Server",
        "criticality": "Critical",
        "asset_value_inr": 500000.0,
        "internet_exposed": True,
        "owner": "SecOps Team",
        "service_id": "SRV-CORE-DB",
    }
    created = create_asset(db_session, data)
    assert created["asset_id"] == unique_id
    assert created["criticality"] == "Critical"
    assert created["internet_exposed"] is True

    # 2. Get
    fetched = get_asset(db_session, unique_id)
    assert fetched["asset_id"] == unique_id
    assert fetched["asset_value_inr"] == 500000.0
    assert "vulnerabilities" in fetched

    # 3. Filter
    listing = list_assets(db_session, criticality="Critical", internet_exposed=True)
    assert listing["summary"]["total_assets"] >= 1
    assert any(a["asset_id"] == unique_id for a in listing["assets"])

    # 4. Update
    updated = update_asset(db_session, unique_id, {"criticality": "High", "asset_value_inr": 600000.0})
    assert updated["criticality"] == "High"
    assert updated["asset_value_inr"] == 600000.0

    # 5. Delete / Deactivate
    res = delete_asset(db_session, unique_id)
    assert res["status"] == "deactivated"


def test_asset_validation_errors(db_session):
    # Missing required asset_id
    with pytest.raises(ValueError, match="asset_id"):
        create_asset(db_session, {"asset_type": "Server"})

    # Invalid criticality
    with pytest.raises(ValueError, match="criticality"):
        create_asset(db_session, {
            "asset_id": "AST-BAD-CRIT",
            "asset_type": "Server",
            "criticality": "SuperExtreme",
        })

    # Negative value
    with pytest.raises(ValueError, match="asset_value_inr"):
        create_asset(db_session, {
            "asset_id": "AST-NEG-VAL",
            "asset_type": "Server",
            "asset_value_inr": -50.0,
        })

