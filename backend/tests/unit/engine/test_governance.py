"""Unit tests for NIST CSF 2.0 Governance Engine (FR-31).

Covers taxonomy loading, identifier validation, mapping normalization,
coverage calculation, gap identification, and compliance disclaimers.
"""

import pytest

from backend.app.engine.governance.mapper import (
    load_nist_taxonomy,
    validate_framework_identifier,
    normalize_mapping_record,
)
from backend.app.engine.governance.gap_analysis import (
    calculate_framework_coverage,
    identify_governance_gaps,
    COMPLIANCE_DISCLAIMER,
)


def test_load_nist_taxonomy():
    """Verify that official NIST CSF 2.0 taxonomy loads all 6 core functions."""
    tax = load_nist_taxonomy()
    assert tax["framework_id"] == "NIST_CSF_2_0"
    functions = tax["functions"]
    expected_funcs = {"GV", "ID", "PR", "DE", "RS", "RC"}
    assert set(functions.keys()) == expected_funcs

    # Verify Protect function categories
    pr_cats = functions["PR"]["categories"]
    assert "PR.AA" in pr_cats
    assert "PR.DS" in pr_cats
    assert "PR.PS" in pr_cats
    assert "PR.IR" in pr_cats


def test_validate_framework_identifier():
    """Verify validation of function, category, and subcategory identifiers."""
    tax = load_nist_taxonomy()

    # Valid Function
    is_valid, func, cat, sub = validate_framework_identifier("PR", tax)
    assert is_valid is True
    assert func == "PR"
    assert cat is None

    # Valid Category
    is_valid, func, cat, sub = validate_framework_identifier("PR.AA", tax)
    assert is_valid is True
    assert func == "PR"
    assert cat == "PR.AA"
    assert sub is None

    # Valid Subcategory
    is_valid, func, cat, sub = validate_framework_identifier("PR.AA-03", tax)
    assert is_valid is True
    assert func == "PR"
    assert cat == "PR.AA"
    assert sub == "PR.AA-03"

    # Invalid identifiers
    assert validate_framework_identifier("INVALID.CODE", tax)[0] is False
    assert validate_framework_identifier("PR.ZZ-99", tax)[0] is False
    assert validate_framework_identifier("", tax)[0] is False


def test_normalize_mapping_record():
    """Verify normalization and evidence-missing status adjustment."""
    # Mapping with evidence
    m1 = {
        "framework_control_or_outcome": "PR.AA-03",
        "control_id": "CTRL-MFA",
        "evidence_ref": "EVID-IDP-MFA",
        "review_status": "mapped",
    }
    norm1 = normalize_mapping_record(m1)
    assert norm1["function_id"] == "PR"
    assert norm1["category_id"] == "PR.AA"
    assert norm1["subcategory_id"] == "PR.AA-03"
    assert norm1["review_status"] == "mapped"

    # Mapping with missing evidence should be flagged 'evidence_missing'
    m2 = {
        "framework_control_or_outcome": "PR.PS-02",
        "control_id": "CTRL-PATCH",
        "evidence_ref": None,
        "review_status": "mapped",
    }
    norm2 = normalize_mapping_record(m2)
    assert norm2["review_status"] == "evidence_missing"

    # Invalid outcome raises ValueError
    with pytest.raises(ValueError, match="Invalid NIST CSF 2.0 identifier"):
        normalize_mapping_record({"framework_control_or_outcome": "FAKE.CAT", "control_id": "C1"})


def test_calculate_framework_coverage():
    """Verify calculation of coverage percentages across functions and categories."""
    mappings = [
        {
            "framework_control_or_outcome": "PR.AA-03",
            "function_id": "PR",
            "category_id": "PR.AA",
            "control_id": "CTRL-MFA",
            "implementation_status": "implemented",
            "review_status": "mapped",
        },
        {
            "framework_control_or_outcome": "DE.CM-09",
            "function_id": "DE",
            "category_id": "DE.CM",
            "control_id": "CTRL-EDR",
            "implementation_status": "implemented",
            "review_status": "mapped",
        },
    ]

    cov = calculate_framework_coverage(mappings)
    assert cov["framework_id"] == "NIST_CSF_2_0"
    assert cov["total_active_mappings"] == 2
    assert cov["overall_coverage_pct"] > 0.0

    # Protect function should reflect covered outcomes
    pr_func = cov["functions"]["PR"]
    assert pr_func["covered_outcomes"] >= 1
    assert pr_func["coverage_pct"] > 0.0

    # Detect function should reflect covered outcomes
    de_func = cov["functions"]["DE"]
    assert de_func["covered_outcomes"] >= 1

    # Mandatory disclaimer must be present
    assert COMPLIANCE_DISCLAIMER in cov["disclaimer"]


def test_identify_governance_gaps_and_unmapped_controls():
    """Verify gap identification, unmapped controls, and risk context escalation."""
    mappings = [
        {
            "framework_control_or_outcome": "PR.AA-03",
            "function_id": "PR",
            "category_id": "PR.AA",
            "control_id": "CTRL-MFA",
            "review_status": "mapped",
            "implementation_status": "implemented",
            "evidence_ref": "EVID-01",
        },
    ]

    all_controls = [
        {"id": "CTRL-MFA", "name": "MFA"},
        {"id": "CTRL-ORPHAN", "name": "Legacy Firewall"},  # Unmapped
    ]

    # High risk context: high EAL and critical vulns
    risk_ctx = {"baseline_eal": 500000.0, "critical_vulns_count": 2}

    gap_res = identify_governance_gaps(
        mappings=mappings,
        all_controls=all_controls,
        risk_context=risk_ctx,
    )

    # 1. Unmapped control detected
    assert gap_res["unmapped_controls_count"] == 1
    assert gap_res["unmapped_controls"][0]["control_id"] == "CTRL-ORPHAN"

    # 2. Gaps identified
    gaps = gap_res["gaps"]
    assert len(gaps) > 0

    # Categories with zero coverage in PR or DE escalate to Critical under high risk
    crit_gaps = [g for g in gaps if g["severity"] == "Critical"]
    assert len(crit_gaps) > 0
    assert any(g["function_id"] in ("PR", "DE") for g in crit_gaps)
