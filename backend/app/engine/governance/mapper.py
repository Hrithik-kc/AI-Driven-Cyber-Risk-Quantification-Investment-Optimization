"""
NIST CSF 2.0 Governance Mapper Engine (FR-31, Section 5.11).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1 & governance-mapping skill:
- Maps controls and evidence to official NIST Cybersecurity Framework 2.0 outcomes.
- Official Functions: GV (Govern), ID (Identify), PR (Protect), DE (Detect), RS (Respond), RC (Recover).
- Review states: mapped, unmapped, evidence_missing, review_required.
- Implementation states: implemented, in_progress, planned, not_implemented.
- Distinguishes mapping coverage from implementation status.
- Never claims compliance certification.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VALID_FUNCTIONS: dict[str, str] = {
    "GV": "Govern",
    "ID": "Identify",
    "PR": "Protect",
    "DE": "Detect",
    "RS": "Respond",
    "RC": "Recover",
}

VALID_REVIEW_STATUSES = {"mapped", "unmapped", "evidence_missing", "review_required"}
VALID_IMPLEMENTATION_STATUSES = {"implemented", "in_progress", "planned", "not_implemented"}


def load_nist_taxonomy(reference_file: str | Path | None = None) -> dict[str, Any]:
    """Load the official NIST CSF 2.0 reference taxonomy from JSON.

    Parameters
    ----------
    reference_file : str | Path | None
        Path to reference JSON file. Defaults to 'data/reference/nist_csf_2_0.json'.

    Returns
    -------
    dict[str, Any]
        Parsed taxonomy structure.
    """
    if reference_file is None:
        candidates = [
            Path(__file__).resolve().parents[4] / "data" / "reference" / "nist_csf_2_0.json",
            Path.cwd() / "data" / "reference" / "nist_csf_2_0.json",
            Path(__file__).resolve().parents[3] / "data" / "reference" / "nist_csf_2_0.json",
        ]
        p = next((c for c in candidates if c.exists()), candidates[0])
    else:
        p = Path(reference_file)

    if not p.exists():
        raise FileNotFoundError(f"NIST CSF 2.0 reference data not found at: {p}")

    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_framework_identifier(
    outcome_id: str,
    taxonomy: dict[str, Any] | None = None,
) -> tuple[bool, str | None, str | None, str | None]:
    """Validate a NIST CSF 2.0 outcome/category/function identifier.

    Parameters
    ----------
    outcome_id : str
        Framework identifier (e.g. 'PR.AA-03', 'PR.AA', or 'PR').
    taxonomy : dict[str, Any] | None
        Loaded NIST CSF 2.0 taxonomy dict. If None, loaded automatically.

    Returns
    -------
    tuple[bool, str | None, str | None, str | None]
        (is_valid, function_id, category_id, subcategory_id)
    """
    if not outcome_id or not isinstance(outcome_id, str):
        return False, None, None, None

    clean_id = outcome_id.strip()
    tax = taxonomy if taxonomy is not None else load_nist_taxonomy()
    functions = tax.get("functions", {})

    # 1. Direct function check (e.g. 'PR')
    if clean_id in functions:
        return True, clean_id, None, None

    # 2. Category check (e.g. 'PR.AA')
    parts = clean_id.split("-")
    cat_code = parts[0]
    func_code = cat_code.split(".")[0] if "." in cat_code else cat_code

    if func_code in functions:
        cats = functions[func_code].get("categories", {})
        if cat_code in cats:
            if len(parts) == 1:
                return True, func_code, cat_code, None
            # Subcategory check (e.g. 'PR.AA-03')
            subcats = cats[cat_code].get("subcategories", [])
            for sc in subcats:
                if sc.get("id") == clean_id:
                    return True, func_code, cat_code, clean_id

    return False, None, None, None


def normalize_mapping_record(
    mapping: dict[str, Any],
    taxonomy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate, normalize, and enrich a single control framework mapping record.

    Parameters
    ----------
    mapping : dict[str, Any]
        Raw mapping dict with keys 'control_id', 'framework_control_or_outcome', etc.
    taxonomy : dict[str, Any] | None
        Loaded NIST CSF 2.0 taxonomy.

    Returns
    -------
    dict[str, Any]
        Validated and enriched mapping record.
    """
    outcome_id = str(mapping.get("framework_control_or_outcome", "")).strip()
    is_valid, func_id, cat_id, sub_id = validate_framework_identifier(outcome_id, taxonomy)

    if not is_valid:
        raise ValueError(
            f"Invalid NIST CSF 2.0 identifier '{outcome_id}' is not a recognized NIST CSF 2.0 outcome. "
            "Must be a recognized Function (e.g. PR), Category (e.g. PR.AA), or Subcategory (e.g. PR.AA-03)."
        )

    control_id = str(mapping.get("control_id", "")).strip()
    if not control_id:
        raise ValueError("Mapping record must contain a non-empty 'control_id'.")

    rev_status = str(mapping.get("review_status", "review_required")).strip().lower()
    if rev_status not in VALID_REVIEW_STATUSES:
        rev_status = "review_required"

    imp_status = str(mapping.get("implementation_status", "planned")).strip().lower()
    if imp_status not in VALID_IMPLEMENTATION_STATUSES:
        imp_status = "planned"

    evidence_ref = mapping.get("evidence_ref")
    if evidence_ref:
        evidence_ref = str(evidence_ref).strip()
    else:
        evidence_ref = None

    # If review status is mapped but evidence is missing, flag evidence_missing
    if rev_status == "mapped" and not evidence_ref:
        rev_status = "evidence_missing"

    return {
        "mapping_id": mapping.get("mapping_id", f"MAP-{control_id}-{outcome_id}"),
        "framework_id": "NIST_CSF_2_0",
        "framework_control_or_outcome": outcome_id,
        "function_id": func_id,
        "category_id": cat_id,
        "subcategory_id": sub_id,
        "control_id": control_id,
        "evidence_ref": evidence_ref,
        "mapping_rationale": mapping.get("mapping_rationale") or f"Mapped {control_id} to {outcome_id}",
        "review_status": rev_status,
        "implementation_status": imp_status,
        "source": mapping.get("source", "UserMapping"),
        "source_date": mapping.get("source_date"),
    }
