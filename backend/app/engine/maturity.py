"""Control Maturity Assessment Engine (FR-26).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.

Defines the CMMI/NIST-aligned 1-5 maturity scale, validates maturity records,
and calculates organizational maturity distributions and metrics.

CRITICAL INVARIANT:
Maturity level is an operational process capability metric and MUST NOT be
automatically converted into effectiveness percentages or risk reduction factors.
"""

from __future__ import annotations

from typing import Any

# Documented 5-level maturity scale based on CMMI and NIST CSF Implementation Tiers
MATURITY_SCALE: dict[int, dict[str, str]] = {
    1: {
        "name": "Initial / Ad-hoc",
        "description": "Processes are unorganized, unpredictable, and reactive. Individual heroics rather than institutional process.",
        "nist_tier_equivalent": "Tier 1 - Partial",
    },
    2: {
        "name": "Managed / Repeatable",
        "description": "Processes are planned and executed in accordance with policy; repeatable at project or department level.",
        "nist_tier_equivalent": "Tier 2 - Risk Informed",
    },
    3: {
        "name": "Defined",
        "description": "Standardized organization-wide procedures are documented, communicated, and integrated into standard workflows.",
        "nist_tier_equivalent": "Tier 3 - Repeatable",
    },
    4: {
        "name": "Quantitatively Managed",
        "description": "Processes are measured and controlled using quantitative quality metrics, telemetry, and predictable indicators.",
        "nist_tier_equivalent": "Tier 4 - Adaptive (Partial)",
    },
    5: {
        "name": "Optimizing",
        "description": "Continuous process improvement driven by quantitative feedback, automation, innovation, and proactive adaptation.",
        "nist_tier_equivalent": "Tier 4 - Adaptive (Full)",
    },
}

MATURITY_DISCLAIMER = (
    "Notice: Control maturity reflects organizational process capability (CMMI/NIST). "
    "It is kept strictly distinct from quantitative risk reduction or effectiveness assumptions."
)


def validate_maturity_level(level: int) -> int:
    """Validate that maturity level is an integer between 1 and 5 inclusive."""
    if not isinstance(level, int) or level < 1 or level > 5:
        raise ValueError(f"Maturity level must be an integer between 1 and 5. Received: {level}")
    return level


def compute_maturity_profile(
    assessments: list[dict[str, Any]],
    total_controls_count: int = 0,
) -> dict[str, Any]:
    """Calculate organizational maturity distributions, averages, and capability gaps.

    Parameters
    ----------
    assessments : list[dict[str, Any]]
        List of latest maturity assessment dictionaries (each with 'maturity_level', 'control_id').
    total_controls_count : int
        Total number of security controls in the catalog to measure coverage.

    Returns
    -------
    dict[str, Any]
        Structured summary with distribution, average, gaps, and scale metadata.
    """
    if not assessments:
        return {
            "total_assessed_controls": 0,
            "total_catalog_controls": total_controls_count,
            "coverage_pct": 0.0,
            "average_maturity": 0.0,
            "distribution": {lvl: 0 for lvl in range(1, 6)},
            "lagging_controls_count": 0,  # levels 1-2
            "mature_controls_count": 0,   # levels 4-5
            "scale": MATURITY_SCALE,
            "disclaimer": MATURITY_DISCLAIMER,
        }

    # Count latest assessment per control
    latest_per_control: dict[str, int] = {}
    for a in assessments:
        cid = str(a.get("control_id", ""))
        lvl = a.get("maturity_level", 1)
        # Assuming list can have multiple, preserve the latest or provided
        latest_per_control[cid] = lvl

    levels = list(latest_per_control.values())
    count = len(levels)
    distribution = {lvl: 0 for lvl in range(1, 6)}
    for lvl in levels:
        if 1 <= lvl <= 5:
            distribution[lvl] += 1

    avg_level = round(sum(levels) / count, 2) if count > 0 else 0.0
    lagging = distribution[1] + distribution[2]
    mature = distribution[4] + distribution[5]
    coverage = round((count / total_controls_count) * 100, 2) if total_controls_count > 0 else 100.0

    return {
        "total_assessed_controls": count,
        "total_catalog_controls": max(total_controls_count, count),
        "coverage_pct": min(coverage, 100.0),
        "average_maturity": avg_level,
        "distribution": distribution,
        "lagging_controls_count": lagging,
        "mature_controls_count": mature,
        "scale": MATURITY_SCALE,
        "disclaimer": MATURITY_DISCLAIMER,
    }

