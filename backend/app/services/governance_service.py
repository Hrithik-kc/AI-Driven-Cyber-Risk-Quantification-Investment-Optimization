"""
NIST CSF 2.0 Governance Service (FR-31, Section 5.11).

Orchestrates database queries (framework mappings, controls, assessment posture),
calls pure engine logic in backend/app/engine/governance/, and delivers
coverage, gap analysis, and summary reports.
"""

from __future__ import annotations

import logging
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import (
    FrameworkMappingRecord,
    Control,
    Assessment,
    VulnerabilityRecord,
)
from backend.app.engine.governance.mapper import (
    load_nist_taxonomy,
    normalize_mapping_record,
)
from backend.app.engine.governance.gap_analysis import (
    calculate_framework_coverage,
    identify_governance_gaps,
    COMPLIANCE_DISCLAIMER,
)

logger = logging.getLogger(__name__)


def get_framework_taxonomy() -> dict[str, Any]:
    """Retrieve the official NIST CSF 2.0 reference taxonomy."""
    return load_nist_taxonomy()


def list_framework_mappings(
    db: Session,
    function_id: str | None = None,
    category_id: str | None = None,
    review_status: str | None = None,
    implementation_status: str | None = None,
    tenant_id: str = "default",
) -> list[dict[str, Any]]:
    """Query current framework mappings from database with optional filters scoped to tenant."""
    query = db.query(FrameworkMappingRecord).filter(
        FrameworkMappingRecord.is_current.is_(True),
        FrameworkMappingRecord.tenant_id == tenant_id,
    )

    if function_id:
        query = query.filter(FrameworkMappingRecord.function_id == function_id.upper())
    if category_id:
        query = query.filter(FrameworkMappingRecord.category_id == category_id.upper())
    if review_status:
        query = query.filter(FrameworkMappingRecord.review_status == review_status.lower())
    if implementation_status:
        query = query.filter(FrameworkMappingRecord.implementation_status == implementation_status.lower())

    records = query.all()
    return [
        {
            "id": r.id,
            "mapping_id": r.mapping_id,
            "framework_id": r.framework_id,
            "framework_control_or_outcome": r.framework_control_or_outcome,
            "function_id": r.function_id,
            "category_id": r.category_id,
            "subcategory_id": r.subcategory_id,
            "control_id": r.control_id,
            "evidence_ref": r.evidence_ref,
            "mapping_rationale": r.mapping_rationale,
            "review_status": r.review_status,
            "implementation_status": r.implementation_status,
            "source": r.source,
            "source_date": r.source_date.isoformat() if r.source_date else None,
            "data_label": r.data_label,
        }
        for r in records
    ]


def create_or_update_mapping(
    db: Session,
    mapping_data: dict[str, Any],
    tenant_id: str = "default",
) -> dict[str, Any]:
    """Validate and persist a single framework mapping record scoped to tenant."""
    norm = normalize_mapping_record(mapping_data)

    existing = (
        db.query(FrameworkMappingRecord)
        .filter(
            FrameworkMappingRecord.mapping_id == norm["mapping_id"],
            FrameworkMappingRecord.tenant_id == tenant_id,
        )
        .first()
    )

    if existing:
        existing.framework_control_or_outcome = norm["framework_control_or_outcome"]
        existing.function_id = norm["function_id"]
        existing.category_id = norm["category_id"]
        existing.subcategory_id = norm["subcategory_id"]
        existing.control_id = norm["control_id"]
        existing.evidence_ref = norm["evidence_ref"]
        existing.mapping_rationale = norm["mapping_rationale"]
        existing.review_status = norm["review_status"]
        existing.implementation_status = norm["implementation_status"]
        existing.source = norm["source"]
        db.commit()
        return norm

    new_rec = FrameworkMappingRecord(
        tenant_id=tenant_id,
        mapping_id=norm["mapping_id"],
        framework_id=norm["framework_id"],
        framework_control_or_outcome=norm["framework_control_or_outcome"],
        function_id=norm["function_id"],
        category_id=norm["category_id"],
        subcategory_id=norm["subcategory_id"],
        control_id=norm["control_id"],
        evidence_ref=norm["evidence_ref"],
        mapping_rationale=norm["mapping_rationale"],
        review_status=norm["review_status"],
        implementation_status=norm["implementation_status"],
        source=norm["source"],
        source_date=norm["source_date"],
        data_label="user_provided",
        is_current=True,
    )
    db.add(new_rec)
    db.commit()
    return norm


def get_governance_coverage(db: Session, tenant_id: str = "default") -> dict[str, Any]:
    """Calculate NIST CSF 2.0 governance coverage using stored mappings for a tenant."""
    mappings = list_framework_mappings(db, tenant_id=tenant_id)
    return calculate_framework_coverage(mappings)


def get_governance_gaps(db: Session, tenant_id: str = "default") -> dict[str, Any]:
    """Analyze framework gaps and unmapped controls with risk linkage for a tenant."""
    mappings = list_framework_mappings(db, tenant_id=tenant_id)

    # Fetch controls scoped to tenant
    controls = db.query(Control).filter(Control.tenant_id == tenant_id).all()
    control_dicts = [{"id": str(c.id), "name": c.name, "cost": c.cost, "effectiveness": c.effectiveness} for c in controls]

    # Build risk context scoped to tenant
    latest_assessment = (
        db.query(Assessment)
        .filter(Assessment.tenant_id == tenant_id)
        .order_by(Assessment.id.desc())
        .first()
    )
    crit_vulns = (
        db.query(VulnerabilityRecord)
        .filter(
            VulnerabilityRecord.tenant_id == tenant_id,
            VulnerabilityRecord.cvss_score >= 9.0,
            VulnerabilityRecord.is_current.is_(True),
        )
        .count()
    )

    risk_context = {
        "baseline_eal": latest_assessment.eal if latest_assessment else 0.0,
        "critical_vulns_count": crit_vulns,
    }

    return identify_governance_gaps(
        mappings=mappings,
        all_controls=control_dicts,
        risk_context=risk_context,
    )


def get_governance_summary(db: Session, tenant_id: str = "default") -> dict[str, Any]:
    """Generate comprehensive executive governance report for a tenant."""
    coverage = get_governance_coverage(db, tenant_id=tenant_id)
    gaps = get_governance_gaps(db, tenant_id=tenant_id)

    return {
        "framework_id": "NIST_CSF_2_0",
        "name": "NIST Cybersecurity Framework 2.0 Governance Report",
        "overall_coverage_pct": coverage["overall_coverage_pct"],
        "total_active_mappings": coverage["total_active_mappings"],
        "total_gaps_identified": gaps["total_gaps_identified"],
        "unmapped_controls_count": gaps["unmapped_controls_count"],
        "missing_evidence_count": gaps["missing_evidence_count"],
        "functions_overview": {
            f_id: {
                "name": f_data["name"],
                "coverage_pct": f_data["coverage_pct"],
                "covered_outcomes": f_data["covered_outcomes"],
                "total_outcomes": f_data["total_outcomes"],
            }
            for f_id, f_data in coverage["functions"].items()
        },
        "critical_and_high_gaps": [
            g for g in gaps["gaps"] if g["severity"] in ("Critical", "High")
        ],
        "disclaimer": COMPLIANCE_DISCLAIMER,
    }


def sync_tenant_framework(db: Session, tenant_id: str = "default") -> dict[str, Any]:
    """Synchronize NIST CSF 2.0 framework controls and mappings for a tenant.

    Seeds canonical controls and mappings from reference datasets into the tenant's
    isolated partition if they do not already exist, and re-computes governance metrics.
    """
    import csv
    from pathlib import Path
    from datetime import datetime, timezone

    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    controls_csv = repo_root / "data" / "sample" / "controls.csv"
    mappings_csv = repo_root / "data" / "sample" / "framework_mappings.csv"

    now = datetime.now(timezone.utc)
    controls_synced = 0
    mappings_synced = 0

    # 1. Sync controls for tenant if file exists
    if controls_csv.exists():
        with open(controls_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                c_name = row.get("control_name") or row.get("name") or row.get("control_id")
                c_cost = float(row.get("cost_inr") or row.get("cost") or 0.0)
                c_eff = float(row.get("effectiveness_assumption") or row.get("effectiveness") or 0.0)
                
                existing_ctrl = (
                    db.query(Control)
                    .filter(Control.tenant_id == tenant_id, Control.name == c_name)
                    .first()
                )
                if not existing_ctrl:
                    new_ctrl = Control(
                        tenant_id=tenant_id,
                        name=c_name,
                        cost=c_cost,
                        effectiveness=c_eff,
                    )
                    db.add(new_ctrl)
                    controls_synced += 1

    # 2. Sync framework mappings for tenant if file exists
    if mappings_csv.exists():
        with open(mappings_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                mapping_id = row.get("mapping_id")
                existing_map = (
                    db.query(FrameworkMappingRecord)
                    .filter(
                        FrameworkMappingRecord.tenant_id == tenant_id,
                        FrameworkMappingRecord.mapping_id == mapping_id,
                    )
                    .first()
                )
                if not existing_map:
                    new_map = FrameworkMappingRecord(
                        tenant_id=tenant_id,
                        mapping_id=mapping_id,
                        framework_id=row.get("framework_id", "NIST_CSF_2_0"),
                        framework_control_or_outcome=row.get("framework_control_or_outcome", ""),
                        function_id=row.get("function_id", ""),
                        category_id=row.get("category_id", ""),
                        subcategory_id=row.get("subcategory_id") or row.get("framework_control_or_outcome", ""),
                        control_id=row.get("control_id", ""),
                        evidence_ref=row.get("evidence_ref") or None,
                        mapping_rationale=row.get("mapping_rationale", ""),
                        review_status=row.get("review_status", "review_required"),
                        implementation_status=row.get("implementation_status", "planned"),
                        source=row.get("source", "FrameworkSync"),
                        source_date=now,
                        data_label="observed",
                        is_current=True,
                    )
                    db.add(new_map)
                    mappings_synced += 1

    db.commit()

    logger.info(
        f"Framework sync completed for tenant '{tenant_id}': "
        f"{controls_synced} controls added, {mappings_synced} mappings added."
    )

    summary = get_governance_summary(db, tenant_id=tenant_id)
    summary["sync_status"] = "success"
    summary["controls_synced"] = controls_synced
    summary["mappings_synced"] = mappings_synced
    return summary
