"""Unit tests for Prioritization and Remediation Engine (FR-28).

Covers multi-factor priority scoring, vulnerability remediation generation,
cost-aware control ranking, and traceable rationales.
"""

import pytest

from backend.app.engine.prioritization import (
    calculate_finding_priority_score,
    generate_vulnerability_remediations,
    rank_control_recommendations,
)


def test_calculate_finding_priority_score_critical_kev_exposed():
    """Verify maximum severity calculation for active KEV exploit on internet-facing critical asset."""
    # Hand calculation:
    # CVSS 10.0 -> (10/10)*40 = 40.0
    # KEV True -> 25.0
    # Critical asset -> 1.0 * 20 = 20.0
    # Internet exposed -> 15.0
    # Total = 40 + 25 + 20 + 15 = 100.0 (Critical)
    res = calculate_finding_priority_score(
        cvss_score=10.0,
        known_exploited=True,
        asset_criticality="Critical",
        internet_exposed=True,
    )

    assert res["priority_score"] == 100.0
    assert res["priority"] == "Critical"
    assert res["cvss_contribution"] == 40.0
    assert res["kev_contribution"] == 25.0
    assert res["criticality_contribution"] == 20.0
    assert res["exposure_contribution"] == 15.0
    assert any("CISA KEV" in d for d in res["risk_drivers"])
    assert any("internet exposure" in d for d in res["risk_drivers"])


def test_calculate_finding_priority_score_low_internal():
    """Verify low priority for minor non-exploited vulnerability on internal asset."""
    # CVSS 2.5 -> (2.5/10)*40 = 10.0
    # KEV False -> 0.0
    # Low asset -> 0.25 * 20 = 5.0
    # Internet exposed False -> 0.0
    # Total = 15.0 (Low)
    res = calculate_finding_priority_score(
        cvss_score=2.5,
        known_exploited=False,
        asset_criticality="Low",
        internet_exposed=False,
    )

    assert res["priority_score"] == 15.0
    assert res["priority"] == "Low"


def test_generate_vulnerability_remediations_sorting_and_slas():
    """Verify remediations are sorted by priority and assign correct SLAs."""
    vulns = [
        {
            "cve_id": "CVE-LOW",
            "asset_id": "AST-2",
            "cvss_score": 4.0,
            "known_exploited": False,
            "status": "open",
        },
        {
            "cve_id": "CVE-CRIT-KEV",
            "asset_id": "AST-1",
            "cvss_score": 9.8,
            "known_exploited": True,
            "status": "open",
        },
        {
            "cve_id": "CVE-RESOLVED",
            "asset_id": "AST-1",
            "cvss_score": 9.8,
            "known_exploited": True,
            "status": "resolved",  # should be excluded
        },
    ]

    assets_map = {
        "AST-1": {"criticality": "Critical", "internet_exposed": True, "service_id": "SRV-PAYMENT"},
        "AST-2": {"criticality": "Low", "internet_exposed": False, "service_id": "SRV-INTERNAL"},
    }

    recs = generate_vulnerability_remediations(vulns, assets_map)

    # Resolved finding must be excluded
    assert len(recs) == 2
    # Highest priority first
    assert recs[0]["target_cve_id"] == "CVE-CRIT-KEV"
    assert recs[0]["priority"] == "Critical"
    assert recs[0]["sla_hours"] == 24
    assert recs[0]["action_type"] == "patching"
    assert "Emergency Patch" in recs[0]["title"]
    assert recs[0]["target_service_id"] == "SRV-PAYMENT"

    assert recs[1]["target_cve_id"] == "CVE-LOW"
    assert recs[1]["priority"] == "Low"


def test_rank_control_recommendations_efficiency_and_budget():
    """Verify control recommendations rank by efficiency (reduction/cost) and calculate ROSI."""
    baseline_eal = 500000.0  # 500k EAL
    controls = [
        {
            "id": "CTRL-WAF",
            "name": "Web Application Firewall",
            "cost": 25000.0,
            "effectiveness": 0.30,  # 150k reduction -> efficiency = 150k/25k = 6.0
        },
        {
            "id": "CTRL-EXPENSIVE",
            "name": "High Cost Consulting",
            "cost": 300000.0,
            "effectiveness": 0.10,  # 50k reduction -> efficiency = 50k/300k = 0.167
        },
    ]

    ranked = rank_control_recommendations(
        candidate_controls=controls,
        baseline_eal=baseline_eal,
        budget=100000.0,
    )

    assert len(ranked) == 2
    # WAF should be top ranked: within budget and high efficiency
    assert ranked[0]["target_control_id"] == "CTRL-WAF"
    assert ranked[0]["estimated_risk_reduction"] == 150000.0
    assert ranked[0]["efficiency_ratio"] == 6.0
    # ROSI = (150k - 25k) / 25k * 100 = 500%
    assert ranked[0]["rosi"] == 500.0
    assert ranked[0]["within_budget"] is True

    # Expensive consulting exceeds budget and has lower efficiency
    assert ranked[1]["target_control_id"] == "CTRL-EXPENSIVE"
    assert ranked[1]["within_budget"] is False


def test_empty_inputs_handling():
    """Verify empty input handling produces empty lists without exceptions."""
    assert generate_vulnerability_remediations([]) == []
    assert rank_control_recommendations([], baseline_eal=100000.0) == []
    assert rank_control_recommendations([{"id": "1", "cost": 100, "effectiveness": 0.2}], baseline_eal=0.0) == []
