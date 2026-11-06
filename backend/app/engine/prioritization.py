"""
Prioritization and Remediation Recommendation Engine (FR-28, Section 5.9).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1:
- Prioritize findings using documented factors: vulnerability severity (CVSS),
  known exploitation (CISA KEV), exposure, asset/service criticality, and financial impact.
- Recommend actionable remediation: patching, configuration/exposure reduction, or control investments.
- Show priority, rationale, cost/impact where known, and execution status separately.
- Cost-aware control recommendation ranking (EAL reduction per dollar).
- Never claim compliance certification or unvalidated loss prediction.
"""

from __future__ import annotations

import math
from typing import Any


CRITICALITY_WEIGHTS: dict[str, float] = {
    "critical": 1.0,
    "high": 0.75,
    "medium": 0.5,
    "low": 0.25,
}


def calculate_finding_priority_score(
    cvss_score: float | None,
    known_exploited: bool = False,
    asset_criticality: str = "Medium",
    internet_exposed: bool = False,
    asset_value_inr: float | None = None,
) -> dict[str, Any]:
    """Calculate multi-factor priority score for a vulnerability finding.

    Formula:
    - CVSS base score contribution (up to 40 points): (cvss / 10.0) * 40
    - Known Exploited (CISA KEV) boost (25 points)
    - Asset Criticality weight (up to 20 points): weight * 20
    - Internet Exposure boost (15 points)

    Total score = min(100.0, CVSS + KEV + Criticality + Exposure).

    Parameters
    ----------
    cvss_score : float | None
        CVSS v3 base score (0.0 to 10.0), or None if unrated.
    known_exploited : bool
        True if the CVE is present in CISA Known Exploited Vulnerabilities catalog.
    asset_criticality : str
        Criticality level of the affected asset ('Critical', 'High', 'Medium', 'Low').
    internet_exposed : bool
        True if the asset is directly exposed to the public internet.
    asset_value_inr : float | None
        Monetary asset replacement or exposure value (optional).

    Returns
    -------
    dict[str, Any]
        Dictionary with composite score, priority tier, and driver breakdown.
    """
    raw_cvss = float(cvss_score) if cvss_score is not None else 5.0
    raw_cvss = max(0.0, min(10.0, raw_cvss))

    cvss_points = round((raw_cvss / 10.0) * 40.0, 2)
    kev_points = 25.0 if known_exploited else 0.0

    crit_key = str(asset_criticality).lower().strip()
    crit_weight = CRITICALITY_WEIGHTS.get(crit_key, 0.5)
    crit_points = round(crit_weight * 20.0, 2)

    exp_points = 15.0 if internet_exposed else 0.0

    composite_score = round(min(100.0, cvss_points + kev_points + crit_points + exp_points), 1)

    if composite_score >= 80.0:
        priority = "Critical"
    elif composite_score >= 60.0:
        priority = "High"
    elif composite_score >= 35.0:
        priority = "Medium"
    else:
        priority = "Low"

    drivers = []
    if raw_cvss >= 9.0:
        drivers.append(f"Critical CVSS severity ({raw_cvss:.1f})")
    elif raw_cvss >= 7.0:
        drivers.append(f"High CVSS severity ({raw_cvss:.1f})")
    if known_exploited:
        drivers.append("Active in-the-wild exploitation confirmed (CISA KEV)")
    if internet_exposed:
        drivers.append("Direct public internet exposure")
    if crit_key in ("critical", "high"):
        drivers.append(f"Host asset has {asset_criticality} business criticality")

    return {
        "priority_score": composite_score,
        "priority": priority,
        "cvss_contribution": cvss_points,
        "kev_contribution": kev_points,
        "criticality_contribution": crit_points,
        "exposure_contribution": exp_points,
        "risk_drivers": drivers,
    }


def generate_vulnerability_remediations(
    vulnerabilities: list[dict[str, Any]],
    assets_map: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Generate prioritized actionable remediation recommendations for vulnerability findings.

    Parameters
    ----------
    vulnerabilities : list[dict[str, Any]]
        List of vulnerability records with 'cve_id', 'asset_id', 'cvss_score',
        'known_exploited', 'status'.
    assets_map : dict[str, dict[str, Any]] | None
        Mapping of asset_id -> asset dict (criticality, internet_exposed, etc.).

    Returns
    -------
    list[dict[str, Any]]
        Sorted list of prioritized remediation actions.
    """
    if not vulnerabilities:
        return []

    assets_lookup = assets_map or {}
    recommendations: list[dict[str, Any]] = []

    for v in vulnerabilities:
        status = str(v.get("status", "open")).lower()
        if status in ("resolved", "mitigated", "closed"):
            continue

        cve_id = str(v.get("cve_id", "UNKNOWN-CVE"))
        asset_id = str(v.get("asset_id", "UNKNOWN-ASSET"))
        cvss = v.get("cvss_score")
        is_kev = bool(v.get("known_exploited", False))

        asset_info = assets_lookup.get(asset_id, {})
        crit = asset_info.get("criticality", "Medium")
        exposed = bool(asset_info.get("internet_exposed", False))
        service_id = asset_info.get("service_id")

        score_data = calculate_finding_priority_score(
            cvss_score=cvss,
            known_exploited=is_kev,
            asset_criticality=crit,
            internet_exposed=exposed,
        )

        prio = score_data["priority"]
        score = score_data["priority_score"]
        drivers = score_data["risk_drivers"]

        # Action type and guidance
        if is_kev and exposed:
            action_type = "patching"
            title = f"Emergency Patch for {cve_id} on {asset_id}"
            sla_hours = 24 if prio == "Critical" else 48
            desc = (
                f"Immediately apply vendor security update for {cve_id} on internet-facing "
                f"asset {asset_id}. Actively exploited in the wild (CISA KEV)."
            )
        elif prio in ("Critical", "High"):
            action_type = "patching"
            title = f"Remediate {cve_id} on {asset_id}"
            sla_hours = 72 if prio == "Critical" else 168
            desc = (
                f"Apply patch or compensating controls for {cve_id} on {asset_id} "
                f"(CVSS {cvss or 'N/A'}, {crit} criticality)."
            )
        else:
            action_type = "patching"
            title = f"Scheduled Maintenance for {cve_id} on {asset_id}"
            sla_hours = 720  # 30 days
            desc = f"Schedule standard patch deployment for {cve_id} on {asset_id} during maintenance window."

        rationale = (
            f"Prioritized with score {score:.1f}/100 ({prio}). Key factors: "
            + (", ".join(drivers) if drivers else "Standard vulnerability finding")
        )

        recommendations.append({
            "recommendation_id": f"REC-VULN-{cve_id}-{asset_id}",
            "title": title,
            "description": desc,
            "action_type": action_type,
            "priority": prio,
            "priority_score": score,
            "target_cve_id": cve_id,
            "target_asset_id": asset_id,
            "target_service_id": service_id,
            "target_control_id": None,
            "sla_hours": sla_hours,
            "execution_status": "recommended",
            "estimated_cost": 0.0,
            "estimated_risk_reduction": round(score * 1000.0, 2),
            "rationale": rationale,
        })

    # Sort descending by priority score
    recommendations.sort(key=lambda r: r["priority_score"], reverse=True)
    return recommendations


def rank_control_recommendations(
    candidate_controls: list[dict[str, Any]],
    baseline_eal: float,
    budget: float | None = None,
) -> list[dict[str, Any]]:
    """Rank candidate security controls by cost-effectiveness and risk reduction efficiency.

    Efficiency = (Estimated EAL Reduction) / Cost

    Parameters
    ----------
    candidate_controls : list[dict[str, Any]]
        List of control dicts with 'id', 'name', 'cost', 'effectiveness'.
    baseline_eal : float
        Baseline Expected Annual Loss ($).
    budget : float | None
        Optional available budget ceiling ($).

    Returns
    -------
    list[dict[str, Any]]
        List of prioritized control recommendations.
    """
    if not candidate_controls or baseline_eal <= 0.0:
        return []

    ranked = []
    cumulative_spend = 0.0

    for c in candidate_controls:
        cid = str(c.get("id", "CTRL-UNKNOWN"))
        name = str(c.get("name", cid))
        cost = float(c.get("cost", 0.0))
        eff = max(0.0, min(1.0, float(c.get("effectiveness", 0.0))))

        # Direct EAL reduction estimate: baseline_eal * effectiveness
        eal_reduction = round(baseline_eal * eff, 2)

        # Efficiency ratio (EAL reduction per dollar spent)
        if cost > 0.0:
            efficiency_ratio = round(eal_reduction / cost, 3)
            # ROSI estimate: (EAL reduction - cost) / cost * 100
            rosi = round(((eal_reduction - cost) / cost) * 100.0, 2)
        else:
            efficiency_ratio = float("inf") if eal_reduction > 0 else 0.0
            rosi = 0.0

        within_budget = (cumulative_spend + cost <= budget) if budget is not None else True

        if efficiency_ratio >= 2.0 or eff >= 0.25:
            prio = "High"
        elif efficiency_ratio >= 1.0 or eff >= 0.15:
            prio = "Medium"
        else:
            prio = "Low"

        rationale = (
            f"Control '{name}' achieves estimated annual loss reduction of {eal_reduction:,.2f} "
            f"({eff * 100:.0f}% effectiveness) at cost of {cost:,.2f}. "
            f"Efficiency ratio: {efficiency_ratio:.2f}."
        )

        ranked.append({
            "recommendation_id": f"REC-CTRL-{cid}",
            "title": f"Implement {name}",
            "description": f"Deploy security control {name} ({cid}) across applicable infrastructure.",
            "action_type": "control_investment",
            "priority": prio,
            "target_cve_id": None,
            "target_asset_id": None,
            "target_control_id": cid,
            "estimated_cost": cost,
            "estimated_risk_reduction": eal_reduction,
            "efficiency_ratio": efficiency_ratio,
            "rosi": rosi,
            "within_budget": within_budget,
            "execution_status": "recommended",
            "rationale": rationale,
        })

    # Sort descending by efficiency ratio and reduction
    ranked.sort(key=lambda r: (r["within_budget"], r["efficiency_ratio"], r["estimated_risk_reduction"]), reverse=True)
    return ranked
