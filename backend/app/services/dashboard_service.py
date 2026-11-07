"""Dashboard Service (FR-29 & FR-30).

Orchestrates live database queries to produce structured executive and technical
dashboards without synthetic or hardcoded metrics.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models import (
    Assessment,
    AssetRecord,
    VulnerabilityRecord,
    IncidentAssumptionRecord,
    Control,
    BusinessServiceRecord,
    DowntimeAssumptionRecord,
    Dataset,
    FrameworkMappingRecord,
    RecommendationRecord,
    ControlMaturityRecord,
)
from backend.app.engine.roi import calculate_rosi


def get_executive_dashboard(
    db: Session,
    assessment_id: int | None = None,
    scenario_id: str | None = None,
) -> dict[str, Any]:
    """Compile executive financial risk quantification metrics (FR-29)."""
    now = datetime.now(timezone.utc)

    # 1. Resolve Assessment
    assessment = None
    if assessment_id is not None:
        assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    else:
        assessment = db.query(Assessment).order_by(Assessment.timestamp.desc()).first()

    has_assessment = assessment is not None

    baseline_eal = assessment.eal if has_assessment else 0.0
    baseline_var = assessment.var_95 if has_assessment else 0.0
    baseline_cvar = assessment.cvar_95 if has_assessment else 0.0

    # 2. Check for active/selected controls to compute spend and residual risk
    controls = db.query(Control).all()
    total_control_cost = sum(c.cost for c in controls) if controls else 0.0

    # Calculate portfolio risk reduction from implemented/active controls (multiplicative reduction)
    remaining_multiplier = 1.0
    for c in controls:
        eff = max(0.0, min(1.0, c.effectiveness))
        remaining_multiplier *= (1.0 - eff)

    total_effectiveness = 1.0 - remaining_multiplier
    estimated_eal_reduction = baseline_eal * total_effectiveness
    residual_eal = max(0.0, baseline_eal - estimated_eal_reduction)
    residual_var = max(0.0, baseline_var * remaining_multiplier)
    residual_cvar = max(0.0, baseline_cvar * remaining_multiplier)

    # 3. Calculate ROSI using exact engine formula
    rosi_calc = calculate_rosi(
        estimated_eal_reduction=estimated_eal_reduction,
        annualized_control_cost=total_control_cost,
    )

    # 4. Count top exposures and gaps
    critical_assets_count = db.query(AssetRecord).filter(
        AssetRecord.is_current.is_(True),
        AssetRecord.criticality == "Critical"
    ).count()

    kev_vulns_count = db.query(VulnerabilityRecord).filter(
        VulnerabilityRecord.is_current.is_(True),
        VulnerabilityRecord.known_exploited.is_(True)
    ).count()

    open_recommendations_count = db.query(RecommendationRecord).filter(
        RecommendationRecord.execution_status.in_(["recommended", "pending", "in_progress"])
    ).count()

    return {
        "status": "success",
        "generated_at": now.isoformat(),
        "timestamp": now.isoformat(),
        "assessment_id": assessment.id if has_assessment else None,
        "assessment_timestamp": assessment.timestamp.isoformat() if has_assessment else None,
        "scenario_id": scenario_id or "BASE-PORTFOLIO",
        "has_data": has_assessment,
        "metrics": {
            "baseline_eal": {
                "value": round(baseline_eal, 2),
                "unit": "INR/year",
                "label": "Baseline Expected Annual Loss",
                "description": "Modeled annualized losses before proposed defensive security investments.",
            },
            "residual_eal": {
                "value": round(residual_eal, 2),
                "unit": "INR/year",
                "label": "Residual Expected Annual Loss",
                "description": "Expected annualized losses after accounting for control portfolio mitigations.",
            },
            "estimated_loss_reduction": {
                "value": round(estimated_eal_reduction, 2),
                "unit": "INR/year",
                "label": "Annual Loss Avoided",
                "description": "Direct reduction in expected losses achieved by the active control portfolio.",
            },
            "var_95": {
                "baseline": round(baseline_var, 2),
                "residual": round(residual_var, 2),
                "reduction": round(max(0.0, baseline_var - residual_var), 2),
                "unit": "INR/year",
                "label": "Value at Risk (95%)",
                "description": "Loss magnitude threshold that will not be exceeded with 95% confidence in a single year.",
            },
            "cvar_95": {
                "baseline": round(baseline_cvar, 2),
                "residual": round(residual_cvar, 2),
                "reduction": round(max(0.0, baseline_cvar - residual_cvar), 2),
                "unit": "INR/year",
                "label": "Conditional VaR / Tail Risk (95%)",
                "description": "Expected loss severity in the worst 5% tail events exceeding the 95th percentile.",
            },
            "security_investment": {
                "value": round(total_control_cost, 2),
                "unit": "INR",
                "label": "Total Security Investment",
                "description": "Total annualized capital and operational cost across active controls.",
            },
            "security_spend": {
                "value": round(total_control_cost, 2),
                "unit": "INR",
                "label": "Total Security Investment",
                "description": "Total annualized capital and operational cost across active controls.",
            },
            "risk_reduction_pct": {
                "value": round(total_effectiveness * 100, 2),
                "unit": "%",
                "label": "Risk Reduction Percentage",
                "description": "Percentage reduction in EAL achieved by deployed security controls.",
            },
            "rosi": {
                "value": rosi_calc["rosi_percentage"],
                "unit": "%",
                "label": "Return on Security Investment (ROSI)",
                "description": rosi_calc["interpretation"],
                "is_positive": rosi_calc["is_positive"],
                "status": rosi_calc["status"],
            },
        },
        "exposure_summary": {
            "critical_assets_count": critical_assets_count,
            "kev_vulnerabilities_count": kev_vulns_count,
            "open_recommendations_count": open_recommendations_count,
            "active_controls_count": len(controls),
        },
        "disclaimer": (
            "Notice: Metrics are quantitative decision-support estimates. "
            "They do not guarantee loss prevention or constitute insurance validation."
        ),
    }


def get_technical_dashboard(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    criticality: str | None = None,
    internet_exposed: bool | None = None,
    cve_id: str | None = None,
    is_kev: bool | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """Compile technical telemetry, data freshness, and scenario assumptions (FR-30)."""
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    offset = (page - 1) * page_size

    # 1. Assets Telemetry with pagination & filter
    asset_query = db.query(AssetRecord).filter(AssetRecord.is_current.is_(True))
    if criticality:
        asset_query = asset_query.filter(AssetRecord.criticality == criticality)
    if internet_exposed is not None:
        asset_query = asset_query.filter(AssetRecord.internet_exposed.is_(internet_exposed))
    if source:
        asset_query = asset_query.filter(AssetRecord.source == source)

    total_assets = asset_query.count()
    assets = asset_query.order_by(AssetRecord.criticality.desc(), AssetRecord.asset_id.asc()).offset(offset).limit(page_size).all()

    asset_items = [
        {
            "asset_id": a.asset_id,
            "asset_type": a.asset_type,
            "criticality": a.criticality,
            "asset_value_inr": a.asset_value_inr,
            "internet_exposed": a.internet_exposed,
            "owner": a.owner,
            "service_id": a.service_id,
            "source": a.source,
            "source_date": a.source_date.isoformat() if a.source_date else None,
            "data_label": a.data_label,
        }
        for a in assets
    ]

    # 2. Vulnerability Telemetry with pagination & filter
    vuln_query = db.query(VulnerabilityRecord).filter(VulnerabilityRecord.is_current.is_(True))
    if cve_id:
        vuln_query = vuln_query.filter(VulnerabilityRecord.cve_id.ilike(f"%{cve_id}%"))
    if is_kev is not None:
        vuln_query = vuln_query.filter(VulnerabilityRecord.known_exploited.is_(is_kev))
    if source:
        vuln_query = vuln_query.filter(VulnerabilityRecord.source == source)

    total_vulns = vuln_query.count()
    vulns = vuln_query.order_by(VulnerabilityRecord.known_exploited.desc(), VulnerabilityRecord.cvss_score.desc()).offset(offset).limit(page_size).all()

    now = datetime.now(timezone.utc)
    vuln_items = []
    for v in vulns:
        sdate = v.source_date
        if sdate and sdate.tzinfo is None:
            sdate = sdate.replace(tzinfo=timezone.utc)
        age_days = (now - sdate).days if sdate else 0
        vuln_items.append({
            "cve_id": v.cve_id,
            "asset_id": v.asset_id,
            "cvss_score": v.cvss_score,
            "known_exploited": v.known_exploited,
            "status": v.status,
            "age_days": max(0, age_days),
            "source": v.source,
            "source_date": v.source_date.isoformat() if v.source_date else None,
            "data_label": v.data_label,
        })

    # 3. Data Source Freshness
    datasets = db.query(Dataset).order_by(Dataset.imported_at.desc()).all()
    sources_summary: dict[str, dict[str, Any]] = {}
    stale_threshold = now - timedelta(days=7)

    for d in datasets:
        sname = d.source_name
        if sname not in sources_summary:
            imp_at = d.imported_at
            if imp_at and imp_at.tzinfo is None:
                imp_at = imp_at.replace(tzinfo=timezone.utc)

            freshness = "fresh" if imp_at and imp_at >= stale_threshold else "stale"
            sources_summary[sname] = {
                "source_name": sname,
                "source_type": d.source_type,
                "last_successful_ingestion": d.imported_at.isoformat() if d.imported_at else None,
                "freshness_status": freshness,
                "latest_status": d.status,
                "dataset_version": d.dataset_version,
                "rows_accepted": d.rows_accepted,
                "rows_rejected": d.rows_rejected,
                "error_details": None if d.status == "accepted" else d.validation_summary,
            }

    # 4. Scenario Assumptions & Models
    incident_assumptions = db.query(IncidentAssumptionRecord).filter(
        IncidentAssumptionRecord.is_current.is_(True)
    ).all()
    downtime_assumptions = db.query(DowntimeAssumptionRecord).filter(
        DowntimeAssumptionRecord.is_current.is_(True)
    ).all()

    scenarios = [
        {
            "scenario_id": ia.scenario_id,
            "event_frequency_per_year": ia.event_frequency_per_year,
            "loss_magnitude_inr": ia.loss_magnitude_inr,
            "source_or_rationale": ia.source_or_rationale,
            "data_label": ia.data_label,
        }
        for ia in incident_assumptions
    ]

    downtime_configs = [
        {
            "scenario_id": da.scenario_id,
            "service_id": da.service_id,
            "asset_id": da.asset_id,
            "outage_duration_hours": da.outage_duration_hours,
            "downtime_cost_per_hour_inr": da.downtime_cost_per_hour_inr,
            "already_in_loss_magnitude": da.already_in_loss_magnitude,
        }
        for da in downtime_assumptions
    ]

    return {
        "status": "success",
        "generated_at": now.isoformat(),
        "timestamp": now.isoformat(),
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_assets": total_assets,
            "total_vulnerabilities": total_vulns,
        },
        "assets": asset_items,
        "assets_telemetry": asset_items,
        "vulnerabilities": vuln_items,
        "vulnerabilities_telemetry": vuln_items,
        "data_source_freshness": list(sources_summary.values()),
        "data_sources_freshness": list(sources_summary.values()),
        "scenario_assumptions": {
            "incident_scenarios": scenarios,
            "downtime_assumptions": downtime_configs,
        },
    }
