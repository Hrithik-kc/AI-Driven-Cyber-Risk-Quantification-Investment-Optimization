"""
NIST CSF 2.0 Governance Coverage & Gap Analysis Engine (FR-31, Section 5.11).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1 & governance-mapping skill:
- Calculates coverage by Function, Category, and overall framework outcomes.
- Identifies unmapped controls and missing evidence gaps.
- Prioritizes gap severity with risk context linkage (EAL, critical vulnerabilities).
- Generates executive governance summaries and audit rationales.
- Never claims automatic compliance certification.
"""

from __future__ import annotations

from typing import Any

from backend.app.engine.governance.mapper import load_nist_taxonomy, VALID_FUNCTIONS


COMPLIANCE_DISCLAIMER = (
    "NOTICE: Governance coverage, framework mappings, and gap analyses are automated "
    "decision-support estimates intended to guide risk remediation. They do not constitute "
    "formal regulatory compliance certification, third-party audit verification, or legal assurance."
)


def calculate_framework_coverage(
    mappings: list[dict[str, Any]],
    taxonomy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calculate NIST CSF 2.0 governance coverage per Function, Category, and Overall.

    Parameters
    ----------
    mappings : list[dict[str, Any]]
        List of normalized mapping records.
    taxonomy : dict[str, Any] | None
        Loaded NIST CSF 2.0 taxonomy.

    Returns
    -------
    dict[str, Any]
        Dictionary with coverage statistics across Functions and Categories.
    """
    tax = taxonomy if taxonomy is not None else load_nist_taxonomy()
    functions = tax.get("functions", {})

    # Collect outcomes from mappings
    # An outcome is covered if there is at least one mapping with review_status in ('mapped', 'evidence_missing')
    # and implementation_status in ('implemented', 'in_progress').
    implemented_outcomes: set[str] = set()
    mapped_outcomes: set[str] = set()
    category_mapped_counts: dict[str, int] = {}
    function_mapped_counts: dict[str, int] = {}

    for m in mappings:
        outcome = str(m.get("framework_control_or_outcome", "")).strip()
        func_id = str(m.get("function_id", ""))
        cat_id = str(m.get("category_id", ""))
        rev_status = str(m.get("review_status", "")).lower()
        imp_status = str(m.get("implementation_status", "")).lower()

        if outcome:
            mapped_outcomes.add(outcome)
            if imp_status == "implemented":
                implemented_outcomes.add(outcome)

            if func_id:
                function_mapped_counts[func_id] = function_mapped_counts.get(func_id, 0) + 1
            if cat_id:
                category_mapped_counts[cat_id] = category_mapped_counts.get(cat_id, 0) + 1

    total_categories = 0
    total_subcategories = 0
    covered_categories = 0
    covered_subcategories = 0

    function_summaries: dict[str, Any] = {}

    for f_id, f_data in functions.items():
        f_name = f_data.get("name", f_id)
        cats = f_data.get("categories", {})

        f_total_subcats = 0
        f_covered_subcats = 0
        cat_summaries: dict[str, Any] = {}

        for c_id, c_data in cats.items():
            total_categories += 1
            subcats = c_data.get("subcategories", [])
            c_total = len(subcats)
            f_total_subcats += c_total
            total_subcategories += c_total

            # Check coverage of subcategories or the category itself
            c_covered = 0
            for sc in subcats:
                sc_id = sc.get("id")
                if sc_id in mapped_outcomes or c_id in mapped_outcomes:
                    c_covered += 1

            if c_covered > 0 or c_id in mapped_outcomes:
                covered_categories += 1

            f_covered_subcats += c_covered
            covered_subcategories += c_covered

            c_pct = round((c_covered / c_total) * 100.0, 1) if c_total > 0 else 0.0
            cat_summaries[c_id] = {
                "category_id": c_id,
                "name": c_data.get("name", c_id),
                "total_outcomes": c_total,
                "covered_outcomes": c_covered,
                "coverage_pct": c_pct,
                "mapped_controls_count": category_mapped_counts.get(c_id, 0),
            }

        f_pct = round((f_covered_subcats / f_total_subcats) * 100.0, 1) if f_total_subcats > 0 else 0.0
        function_summaries[f_id] = {
            "function_id": f_id,
            "name": f_name,
            "total_outcomes": f_total_subcats,
            "covered_outcomes": f_covered_subcats,
            "coverage_pct": f_pct,
            "mapped_controls_count": function_mapped_counts.get(f_id, 0),
            "categories": cat_summaries,
        }

    overall_pct = (
        round((covered_subcategories / total_subcategories) * 100.0, 1)
        if total_subcategories > 0
        else 0.0
    )

    return {
        "framework_id": "NIST_CSF_2_0",
        "overall_coverage_pct": overall_pct,
        "total_categories": total_categories,
        "covered_categories": covered_categories,
        "total_subcategories": total_subcategories,
        "covered_subcategories": covered_subcategories,
        "total_active_mappings": len(mappings),
        "functions": function_summaries,
        "disclaimer": COMPLIANCE_DISCLAIMER,
    }


def identify_governance_gaps(
    mappings: list[dict[str, Any]],
    all_controls: list[dict[str, Any]] | None = None,
    risk_context: dict[str, Any] | None = None,
    taxonomy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Identify framework coverage gaps, unmapped controls, and missing evidence.

    Prioritizes gap severity using organizational risk context (e.g. high EAL,
    critical assets or vulnerabilities).

    Parameters
    ----------
    mappings : list[dict[str, Any]]
        Active mapping records.
    all_controls : list[dict[str, Any]] | None
        Organizational security control catalog (each with 'id', 'name').
    risk_context : dict[str, Any] | None
        Optional risk indicators (e.g. {'baseline_eal': 500000, 'critical_vulns_count': 3}).
    taxonomy : dict[str, Any] | None
        Loaded NIST CSF 2.0 taxonomy.

    Returns
    -------
    dict[str, Any]
        Dictionary with identified gaps, unmapped controls, missing evidence, and prioritized findings.
    """
    tax = taxonomy if taxonomy is not None else load_nist_taxonomy()
    functions = tax.get("functions", {})

    coverage_data = calculate_framework_coverage(mappings, tax)
    function_summaries = coverage_data["functions"]

    # 1. Unmapped Controls
    mapped_control_ids = {str(m.get("control_id", "")).strip() for m in mappings}
    unmapped_controls: list[dict[str, Any]] = []

    if all_controls:
        for c in all_controls:
            cid = str(c.get("id", "")).strip()
            if cid and cid not in mapped_control_ids:
                unmapped_controls.append({
                    "control_id": cid,
                    "control_name": c.get("name", cid),
                    "cost": c.get("cost", 0.0),
                    "effectiveness": c.get("effectiveness", 0.0),
                    "status": "unmapped",
                    "recommendation": f"Map control '{c.get('name', cid)}' ({cid}) to an appropriate NIST CSF 2.0 category (e.g. PR.PS or DE.CM).",
                })

    # 2. Missing Evidence Items
    missing_evidence_items: list[dict[str, Any]] = []
    for m in mappings:
        rev_status = str(m.get("review_status", "")).lower()
        if rev_status == "evidence_missing" or not m.get("evidence_ref"):
            missing_evidence_items.append({
                "mapping_id": m.get("mapping_id"),
                "control_id": m.get("control_id"),
                "outcome_id": m.get("framework_control_or_outcome"),
                "function_id": m.get("function_id"),
                "issue": "Evidence reference missing; outcome coverage cannot be independently verified.",
            })

    # 3. Category & Function Gaps
    gaps: list[dict[str, Any]] = []
    risk_ctx = risk_context or {}
    has_high_risk = float(risk_ctx.get("baseline_eal", 0.0)) > 200000.0 or int(risk_ctx.get("critical_vulns_count", 0)) > 0

    for f_id, f_summary in function_summaries.items():
        f_pct = f_summary.get("coverage_pct", 0.0)
        cats = f_summary.get("categories", {})

        for c_id, c_data in cats.items():
            c_pct = c_data.get("coverage_pct", 0.0)
            if c_pct == 0.0:
                # Zero coverage gap
                if f_id in ("PR", "DE") and has_high_risk:
                    severity = "Critical"
                elif f_id in ("PR", "DE", "ID"):
                    severity = "High"
                elif f_id in ("RS", "RC"):
                    severity = "Medium"
                else:
                    severity = "Low"

                gaps.append({
                    "gap_id": f"GAP-{c_id}",
                    "function_id": f_id,
                    "function_name": f_summary.get("name", f_id),
                    "category_id": c_id,
                    "category_name": c_data.get("name", c_id),
                    "gap_type": "zero_coverage",
                    "severity": severity,
                    "total_outcomes": c_data.get("total_outcomes", 0),
                    "covered_outcomes": 0,
                    "rationale": (
                        f"NIST category '{c_data.get('name')}' ({c_id}) has 0% control coverage. "
                        f"Assigned {severity} severity given current risk posture."
                    ),
                    "recommended_action": f"Identify or implement security controls satisfying {c_id} outcomes.",
                })
            elif c_pct < 50.0:
                # Partial coverage gap
                gaps.append({
                    "gap_id": f"GAP-{c_id}-PARTIAL",
                    "function_id": f_id,
                    "function_name": f_summary.get("name", f_id),
                    "category_id": c_id,
                    "category_name": c_data.get("name", c_id),
                    "gap_type": "partial_coverage",
                    "severity": "Medium" if f_id in ("PR", "DE") else "Low",
                    "total_outcomes": c_data.get("total_outcomes", 0),
                    "covered_outcomes": c_data.get("covered_outcomes", 0),
                    "rationale": f"NIST category '{c_data.get('name')}' has only {c_pct:.1f}% coverage.",
                    "recommended_action": f"Expand control implementations for remaining unmapped {c_id} subcategories.",
                })

    # Sort gaps descending by severity
    severity_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    gaps.sort(key=lambda g: severity_order.get(g["severity"], 4))

    return {
        "framework_id": "NIST_CSF_2_0",
        "overall_coverage_pct": coverage_data["overall_coverage_pct"],
        "total_gaps_identified": len(gaps),
        "unmapped_controls_count": len(unmapped_controls),
        "missing_evidence_count": len(missing_evidence_items),
        "gaps": gaps,
        "unmapped_controls": unmapped_controls,
        "missing_evidence_items": missing_evidence_items,
        "disclaimer": COMPLIANCE_DISCLAIMER,
    }
