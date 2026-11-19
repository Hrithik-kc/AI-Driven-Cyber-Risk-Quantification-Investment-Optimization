"""ROI and ROSI with zero-cost handling (Section 5.8, PRD).

Pure calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from typing import Any


def calculate_rosi(
    estimated_eal_reduction: float,
    annualized_control_cost: float,
) -> dict[str, Any]:
    """Calculate Return on Security Investment (ROSI).

    ROSI = ((Annual Loss Reduction - Annualized Cost) / Annualized Cost) * 100

    Parameters
    ----------
    estimated_eal_reduction : float
        Avoided annual loss in currency (Baseline EAL - Residual EAL).
    annualized_control_cost : float
        Annualized defensive control expenditure in currency.

    Returns
    -------
    dict[str, Any]
        Dictionary with:
        - rosi: float
        - rosi_percentage: float
        - avoided_loss: float
        - control_cost: float
        - is_defined: bool
        - is_positive: bool
        - status: str ('positive', 'negative', 'break_even', 'undefined')
        - explanation: str
        - interpretation: str
    """
    if annualized_control_cost <= 0:
        msg = "Zero annualized control expenditure: ROSI is undefined."
        return {
            "rosi": 0.0,
            "rosi_percentage": 0.0,
            "avoided_loss": float(estimated_eal_reduction),
            "control_cost": 0.0,
            "is_defined": False,
            "is_positive": False,
            "status": "undefined",
            "explanation": msg,
            "interpretation": msg,
        }

    net_benefit = float(estimated_eal_reduction) - float(annualized_control_cost)
    rosi_ratio = net_benefit / float(annualized_control_cost)
    rosi_pct = rosi_ratio * 100.0

    if rosi_ratio > 0:
        status = "positive"
        is_pos = True
    elif rosi_ratio < 0:
        status = "negative"
        is_pos = False
    else:
        status = "break_even"
        is_pos = False

    explanation = (
        f"Net risk reduction of {estimated_eal_reduction:,.2f} against cost "
        f"of {annualized_control_cost:,.2f} yields {rosi_pct:.2f}% ROSI."
    )

    return {
        "rosi": round(rosi_ratio, 4),
        "rosi_percentage": round(rosi_pct, 2),
        "avoided_loss": round(float(estimated_eal_reduction), 2),
        "control_cost": round(float(annualized_control_cost), 2),
        "is_defined": True,
        "is_positive": is_pos,
        "status": status,
        "explanation": explanation,
        "interpretation": explanation,
    }


def calculate_roi(
    annual_loss_reduction: float,
    annualized_cost: float,
) -> dict[str, Any]:
    """Calculate Return on Investment alias."""
    return calculate_rosi(
        estimated_eal_reduction=annual_loss_reduction,
        annualized_control_cost=annualized_cost,
    )
