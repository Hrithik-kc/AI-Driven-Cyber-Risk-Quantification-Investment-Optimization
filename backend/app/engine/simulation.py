"""
Frequency-severity simulation, VaR, CVaR (seeded).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from __future__ import annotations

from backend.app.engine.math_engine import run_monte_carlo, compute_loss_exceedance_curve

__all__ = ["run_monte_carlo", "compute_loss_exceedance_curve"]
