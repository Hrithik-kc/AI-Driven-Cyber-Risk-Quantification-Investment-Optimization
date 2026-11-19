"""
Business Impact & Operational Downtime Service (FR-25).

Orchestrates database queries (assets, services, downtime assumptions),
calls pure engine calculations in backend/app/engine/business_impact.py,
and provides structured responses for API routes.
"""

from __future__ import annotations

import logging
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    AssetRecord,
    BusinessServiceRecord,
    DowntimeAssumptionRecord,
    Assessment,
)
from backend.app.engine.business_impact import (
    calculate_downtime_loss,
    calculate_asset_business_impact,
    aggregate_business_impact,
    integrate_downtime_with_risk,
)

logger = logging.getLogger(__name__)


def calculate_impact_direct(
    outage_hours: float,
    hourly_cost: float,
    direct_loss: float = 0.0,
    already_in_loss_magnitude: bool = False,
    cost_categories: list[str] | dict[str, float] | None = None,
    asset_id: str | None = None,
    service_id: str | None = None,
    criticality: str = "Medium",
    integrate_risk: bool = False,
    lef: float | None = None,
    base_lm_mean: float | None = None,
    base_lm_std: float = 0.0,
    iterations: int = 10000,
    random_seed: int | None = 42,
) -> dict[str, Any]:
    """Execute direct business impact calculation with optional risk simulation integration."""
    impact = calculate_asset_business_impact(
        asset_id=asset_id or "DIRECT-INPUT",
        criticality=criticality,
        service_id=service_id,
        outage_hours=outage_hours,
        hourly_cost=hourly_cost,
        direct_loss=direct_loss,
        already_in_loss_magnitude=already_in_loss_magnitude,
        cost_categories=cost_categories,
    )

    result: dict[str, Any] = {"impact": impact}

    if integrate_risk and lef is not None and base_lm_mean is not None:
        risk_integration = integrate_downtime_with_risk(
            lef=lef,
            base_lm_mean=base_lm_mean,
            base_lm_std=base_lm_std,
            downtime_loss=impact["gross_downtime_loss"],
            already_subsumed=already_in_loss_magnitude,
            iterations=iterations,
            random_seed=random_seed,
        )
        result["risk_integration"] = risk_integration

    return result


def calculate_impact_from_db(
    db: Session,
    scenario_id: str | None = None,
    service_id: str | None = None,
    asset_id: str | None = None,
    integrate_with_latest_assessment: bool = False,
) -> dict[str, Any]:
    """Compute business impact by resolving stored downtime assumptions and assets."""
    query = db.query(DowntimeAssumptionRecord).filter(DowntimeAssumptionRecord.is_current.is_(True))

    if scenario_id:
        query = query.filter(DowntimeAssumptionRecord.scenario_id == scenario_id)
    if service_id:
        query = query.filter(DowntimeAssumptionRecord.service_id == service_id)
    if asset_id:
        query = query.filter(DowntimeAssumptionRecord.asset_id == asset_id)

    records = query.all()
    if not records and asset_id:
        # Fallback to asset record defaults if asset exists
        asset = db.query(AssetRecord).filter(AssetRecord.asset_id == asset_id, AssetRecord.is_current.is_(True)).first()
        if not asset:
            raise LookupError(f"No asset or downtime assumption found for asset_id '{asset_id}'")
        # Default assumption based on criticality
        default_hourly = 100000.0 if asset.criticality == "Critical" else 25000.0
        records = [
            DowntimeAssumptionRecord(
                scenario_id="DEFAULT-SCENARIO",
                asset_id=asset.asset_id,
                service_id=asset.service_id,
                outage_duration_hours=8.0,
                downtime_cost_per_hour_inr=default_hourly,
                already_in_loss_magnitude=False,
                direct_loss_inr=0.0,
                source="AssetCriticalityDefault",
                data_label="synthetic",
            )
        ]

    impact_items: list[dict[str, Any]] = []
    for r in records:
        # Determine criticality from asset or service
        crit = "Medium"
        if r.asset_id:
            asset = db.query(AssetRecord).filter(AssetRecord.asset_id == r.asset_id, AssetRecord.is_current.is_(True)).first()
            if asset:
                crit = asset.criticality

        cat_list = [c.strip() for c in r.included_cost_categories.split(";")] if r.included_cost_categories else None

        item = calculate_asset_business_impact(
            asset_id=r.asset_id or "GENERIC-ASSET",
            criticality=crit,
            service_id=r.service_id,
            outage_hours=r.outage_duration_hours,
            hourly_cost=r.downtime_cost_per_hour_inr,
            direct_loss=r.direct_loss_inr,
            already_in_loss_magnitude=r.already_in_loss_magnitude,
            cost_categories=cat_list,
        )
        item["scenario_id"] = r.scenario_id
        impact_items.append(item)

    aggregated = aggregate_business_impact(impact_items)

    result: dict[str, Any] = {
        "items": impact_items,
        "aggregation": aggregated,
    }

    if integrate_with_latest_assessment:
        latest = db.query(Assessment).order_by(Assessment.id.desc()).first()
        if latest:
            risk_res = integrate_downtime_with_risk(
                lef=latest.lef,
                base_lm_mean=latest.lm_mean,
                base_lm_std=latest.lm_std,
                downtime_loss=aggregated["total_incremental_downtime_loss"],
                already_subsumed=False,
            )
            result["risk_integration"] = risk_res

    return result


def get_business_services_overview(db: Session) -> list[dict[str, Any]]:
    """Return all current business services enriched with associated assets and downtime assumptions."""
    services = db.query(BusinessServiceRecord).filter(BusinessServiceRecord.is_current.is_(True)).all()
    results = []
    for s in services:
        asset_count = db.query(AssetRecord).filter(AssetRecord.service_id == s.service_id, AssetRecord.is_current.is_(True)).count()
        results.append({
            "service_id": s.service_id,
            "name": s.name,
            "criticality": s.criticality,
            "owner": s.owner,
            "dependencies": s.dependencies.split(";") if s.dependencies else [],
            "associated_assets_count": asset_count,
            "source": s.source,
            "source_date": s.source_date.isoformat() if s.source_date else None,
        })
    return results
