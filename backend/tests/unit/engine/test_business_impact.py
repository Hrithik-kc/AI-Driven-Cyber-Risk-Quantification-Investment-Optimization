"""Unit tests for Business Impact & Operational Downtime Analysis Engine (FR-25).

Hand-calculated test cases covering downtime loss, double-counting prevention,
asset linkage, multi-item aggregation, and Monte Carlo risk integration.
"""

import pytest

from backend.app.engine.business_impact import (
    calculate_downtime_loss,
    calculate_asset_business_impact,
    aggregate_business_impact,
    integrate_downtime_with_risk,
)


def test_calculate_downtime_loss_standard():
    """Verify standard Downtime Loss = Outage Duration x Hourly Cost."""
    # Hand calculation:
    # 8 hours * 50,000 INR/hr = 400,000 INR gross downtime loss.
    # Direct loss: 100,000 INR. Total loss = 500,000 INR.
    res = calculate_downtime_loss(
        outage_hours=8.0,
        hourly_cost=50000.0,
        direct_loss=100000.0,
        already_in_loss_magnitude=False,
    )

    assert res["outage_duration_hours"] == 8.0
    assert res["hourly_downtime_cost"] == 50000.0
    assert res["gross_downtime_loss"] == 400000.0
    assert res["direct_loss"] == 100000.0
    assert res["incremental_downtime_loss"] == 400000.0
    assert res["total_financial_loss"] == 500000.0
    assert res["double_counting_prevented"] is False
    assert "Downtime loss of 400,000.00" in res["rationale"]


def test_calculate_downtime_loss_double_counting_prevention():
    """Verify that when already subsumed in loss magnitude, incremental downtime loss is 0."""
    # Hand calculation:
    # Gross downtime loss = 24 * 100,000 = 2,400,000.
    # Because already_in_loss_magnitude is True, incremental = 0, total = direct (500,000).
    res = calculate_downtime_loss(
        outage_hours=24.0,
        hourly_cost=100000.0,
        direct_loss=500000.0,
        already_in_loss_magnitude=True,
    )

    assert res["gross_downtime_loss"] == 2400000.0
    assert res["incremental_downtime_loss"] == 0.0
    assert res["total_financial_loss"] == 500000.0
    assert res["double_counting_prevented"] is True
    assert "already included in the incident loss magnitude" in res["rationale"]


def test_calculate_downtime_loss_zero_values():
    """Verify handling of zero outage hours and zero hourly costs."""
    res = calculate_downtime_loss(outage_hours=0.0, hourly_cost=0.0, direct_loss=0.0)
    assert res["gross_downtime_loss"] == 0.0
    assert res["incremental_downtime_loss"] == 0.0
    assert res["total_financial_loss"] == 0.0


def test_calculate_downtime_loss_invalid_inputs():
    """Verify negative and invalid values raise ValueError."""
    with pytest.raises(ValueError, match="Outage hours must be a non-negative"):
        calculate_downtime_loss(outage_hours=-5.0, hourly_cost=1000.0)

    with pytest.raises(ValueError, match="Hourly downtime cost must be a non-negative"):
        calculate_downtime_loss(outage_hours=10.0, hourly_cost=-1000.0)

    with pytest.raises(ValueError, match="Direct loss must be a non-negative"):
        calculate_downtime_loss(outage_hours=10.0, hourly_cost=1000.0, direct_loss=-50.0)


def test_cost_categories_breakdown():
    """Verify proportional cost category breakdown."""
    categories = {"lost_revenue": 0.6, "productivity_loss": 0.3, "regulatory_fines": 0.1}
    res = calculate_downtime_loss(
        outage_hours=10.0,
        hourly_cost=10000.0,  # 100,000 gross
        cost_categories=categories,
    )

    breakdown = res["category_breakdown"]
    assert breakdown["lost_revenue"] == 60000.0
    assert breakdown["productivity_loss"] == 30000.0
    assert breakdown["regulatory_fines"] == 10000.0


def test_calculate_asset_business_impact():
    """Verify asset-level calculation binds asset details and service linkage."""
    res = calculate_asset_business_impact(
        asset_id="AST-101",
        asset_name="Core Payment Server",
        criticality="Critical",
        service_id="SRV-PAYMENT",
        outage_hours=12.0,
        hourly_cost=200000.0,
        direct_loss=50000.0,
    )

    assert res["asset_id"] == "AST-101"
    assert res["asset_name"] == "Core Payment Server"
    assert res["criticality"] == "Critical"
    assert res["service_id"] == "SRV-PAYMENT"
    assert res["gross_downtime_loss"] == 2400000.0
    assert res["total_financial_loss"] == 2450000.0


def test_aggregate_business_impact():
    """Verify multi-asset aggregation math."""
    items = [
        {
            "asset_id": "AST-1",
            "criticality": "Critical",
            "outage_duration_hours": 10.0,
            "gross_downtime_loss": 1000000.0,
            "incremental_downtime_loss": 1000000.0,
            "direct_loss": 200000.0,
            "total_financial_loss": 1200000.0,
            "double_counting_prevented": False,
        },
        {
            "asset_id": "AST-2",
            "criticality": "High",
            "outage_duration_hours": 5.0,
            "gross_downtime_loss": 250000.0,
            "incremental_downtime_loss": 0.0,
            "direct_loss": 50000.0,
            "total_financial_loss": 50000.0,
            "double_counting_prevented": True,
        },
    ]

    agg = aggregate_business_impact(items)
    assert agg["total_items"] == 2
    assert agg["total_gross_downtime_loss"] == 1250000.0
    assert agg["total_incremental_downtime_loss"] == 1000000.0
    assert agg["total_direct_loss"] == 250000.0
    assert agg["total_financial_loss"] == 1250000.0
    assert agg["total_outage_hours"] == 15.0
    assert agg["critical_items_count"] == 1
    assert agg["double_counting_preventions_count"] == 1
    assert agg["criticality_breakdown"]["Critical"] == 1200000.0
    assert agg["criticality_breakdown"]["High"] == 50000.0


def test_integrate_downtime_with_risk():
    """Verify Monte Carlo risk integration increases EAL by LEF * downtime loss."""
    # LEF = 0.5, Base LM = 100,000, Downtime loss = 200,000
    # Expected EAL change = 0.5 * 200,000 = 100,000
    res = integrate_downtime_with_risk(
        lef=0.5,
        base_lm_mean=100000.0,
        base_lm_std=0.0,
        downtime_loss=200000.0,
        already_subsumed=False,
        iterations=5000,
        random_seed=42,
    )

    b_eal = res["baseline_metrics"]["eal"]
    i_eal = res["integrated_metrics"]["eal"]
    delta_eal = res["metric_changes"]["delta_eal"]

    # In deterministic lognormal (std=0), baseline EAL = 0.5 * 100,000 = 50,000
    # Integrated EAL = 0.5 * 300,000 = 150,000
    assert b_eal == pytest.approx(50000.0, rel=0.05)
    assert i_eal == pytest.approx(150000.0, rel=0.05)
    assert delta_eal == pytest.approx(100000.0, rel=0.05)
    assert res["double_counting_prevented"] is False


def test_integrate_downtime_with_risk_already_subsumed():
    """Verify that when already subsumed, integrated metrics exactly equal baseline."""
    res = integrate_downtime_with_risk(
        lef=0.25,
        base_lm_mean=200000.0,
        base_lm_std=0.2,
        downtime_loss=150000.0,
        already_subsumed=True,
        iterations=5000,
        random_seed=42,
    )

    assert res["baseline_metrics"]["eal"] == res["integrated_metrics"]["eal"]
    assert res["metric_changes"]["delta_eal"] == 0.0
    assert res["double_counting_prevented"] is True
