"""
Optimization service — orchestrates DB + engine.

Connects the database models (Assessment, Control) to the pure optimization engine.
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import Assessment, Control
from backend.app.engine.optimizer.solve import optimize_control_portfolio


def run_portfolio_optimization(
    db: Session,
    budget: float,
    baseline_eal: float | None = None,
    mandatory_controls: list[int | str] | None = None,
    excluded_controls: list[int | str] | None = None,
    dependencies: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Orchestrate control investment optimization against stored DB controls.

    Parameters
    ----------
    db : Session
        SQLAlchemy database session.
    budget : float
        Available budget ceiling ($).
    baseline_eal : float, optional
        Baseline EAL override. If not supplied, taken from the latest assessment.
    mandatory_controls : list, optional
        IDs of controls that must be selected.
    excluded_controls : list, optional
        IDs of controls that must not be selected.
    dependencies : dict, optional
        Prerequisite relationships (child -> [parents]).

    Returns
    -------
    dict with optimization results conforming to PRD v2.1.
    """
    latest: Assessment | None = (
        db.query(Assessment).order_by(Assessment.id.desc()).first()
    )

    if baseline_eal is None:
        if latest is None:
            raise ValueError("No baseline assessment found in database. Run assessment first.")
        baseline_eal = latest.eal

    baseline_var = latest.var_95 if latest is not None else None
    baseline_cvar = latest.cvar_95 if latest is not None else None

    # Load candidate controls from DB
    controls_db = db.query(Control).all()
    controls_list: list[dict[str, Any]] = [
        {
            "id": c.id,
            "name": c.name,
            "cost": float(c.cost),
            "effectiveness": float(c.effectiveness),
        }
        for c in controls_db
    ]

    return optimize_control_portfolio(
        baseline_eal=float(baseline_eal),
        controls=controls_list,
        budget=float(budget),
        mandatory_controls=mandatory_controls,
        excluded_controls=excluded_controls,
        dependencies=dependencies,
        baseline_var=baseline_var,
        baseline_cvar=baseline_cvar,
    )
