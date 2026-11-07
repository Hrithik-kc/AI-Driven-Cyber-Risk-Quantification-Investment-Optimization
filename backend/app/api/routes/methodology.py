"""Routes for Methodology Documentation and Equations (FR-20).

Serves maintained mathematical formulations, modeling assumptions, and limitations.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from fastapi import APIRouter, HTTPException, Path as PathParam

router = APIRouter(prefix="/api/methodology", tags=["methodology"])

def _find_docs_dir() -> Path:
    curr = Path(__file__).resolve().parent
    for _ in range(6):
        if (curr / "docs" / "methodology").exists():
            return curr / "docs" / "methodology"
        curr = curr.parent
    return Path(__file__).resolve().parent.parent.parent.parent.parent / "docs" / "methodology"

DOCS_DIR = _find_docs_dir()

SECTIONS_CATALOG = {
    "formulas": {
        "title": "Mathematical Formulations",
        "file": "formulas.md",
        "description": "Formulas for Monte Carlo Poisson/Lognormal simulation, EAL, VaR, CVaR, Knapsack optimization, ROSI, and Downtime loss.",
    },
    "assumptions": {
        "title": "Modeling Assumptions",
        "file": "assumptions.md",
        "description": "Statistical independence, Poisson frequency, lognormal severity, and data provenance labeling hierarchy.",
    },
    "limitations": {
        "title": "Limitations & Disclaimers",
        "file": "limitations.md",
        "description": "Decision-support boundary, epistemic uncertainty, sparse event limits, and non-compliance disclaimers.",
    },
}


@router.get("")
def list_methodology_sections() -> dict[str, Any]:
    """Retrieve catalog of all quantitative methodology documentation sections."""
    sections = []
    for key, info in SECTIONS_CATALOG.items():
        sections.append({
            "section_key": key,
            "title": info["title"],
            "description": info["description"],
        })
    return {
        "sections": sections,
        "disclaimer": "All models are decision-support estimates requiring qualified human interpretation.",
    }


@router.get("/{section}")
def get_methodology_section(
    section: str = PathParam(..., description="Section key (e.g. formulas, assumptions, limitations)"),
) -> dict[str, Any]:
    """Retrieve full text and metadata for a specific methodology section."""
    sec_key = section.strip().lower()
    if sec_key not in SECTIONS_CATALOG:
        # Also map alias keys
        alias_map = {
            "simulation": "formulas",
            "optimization": "formulas",
            "rosi": "formulas",
            "business-impact": "formulas",
            "governance": "formulas",
        }
        if sec_key in alias_map:
            sec_key = alias_map[sec_key]
        else:
            raise HTTPException(
                status_code=404,
                detail=f"Methodology section '{section}' not found. Valid sections: {', '.join(SECTIONS_CATALOG.keys())}.",
            )

    info = SECTIONS_CATALOG[sec_key]
    file_path = DOCS_DIR / info["file"]

    content = ""
    if file_path.exists():
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
    else:
        content = f"# {info['title']}\n\nContent file {info['file']} not found."

    return {
        "section_key": sec_key,
        "title": info["title"],
        "description": info["description"],
        "content_markdown": content,
    }
