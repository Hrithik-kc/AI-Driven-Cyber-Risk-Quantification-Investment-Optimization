"""
Optimizer engine package.

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
"""

from backend.app.engine.optimizer.constraints import (
    apply_budget_constraint,
    apply_dependency_constraints,
    apply_excluded_constraints,
    apply_mandatory_constraints,
    validate_constraint_feasibility,
)
from backend.app.engine.optimizer.model import build_eal_optimization_model
from backend.app.engine.optimizer.solve import (
    optimize_control_portfolio,
    solve_investment_optimization,
)

__all__ = [
    "optimize_control_portfolio",
    "solve_investment_optimization",
    "build_eal_optimization_model",
    "apply_budget_constraint",
    "apply_mandatory_constraints",
    "apply_excluded_constraints",
    "apply_dependency_constraints",
    "validate_constraint_feasibility",
]
