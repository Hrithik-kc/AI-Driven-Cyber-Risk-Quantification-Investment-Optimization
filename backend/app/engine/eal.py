"""
Expected Annual Loss = LEF x LM.

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1 Section 5.5:
EAL = Loss Event Frequency (LEF, events/year) * Loss Magnitude (LM, $/event).
"""

from __future__ import annotations


def calculate_eal(lef: float, lm: float) -> float:
    """Calculate Expected Annual Loss (EAL).

    Parameters
    ----------
    lef : float
        Annual Loss Event Frequency (0.0 to 1.0).
    lm : float
        Average Loss Magnitude per incident ($).

    Returns
    -------
    float
        Expected Annual Loss ($/year).
    """
    if not (0.0 <= lef <= 1.0):
        raise ValueError(f"LEF must be in [0.0, 1.0]; got {lef}")
    if lm < 0:
        raise ValueError(f"LM must be non-negative; got {lm}")

    return round(float(lef * lm), 2)
