"""
Stress Testing Service — Orchestrates Database + Stress Engine.

Connects the database models (Assessment, Control) to the pure calculation stress engine.
Per PRD v2.1 FR-27:
- Accepts baseline risk inputs or loads them from a historical Assessment.
- Supports single or multi-scenario stress evaluations.
- Coordinates control retrieval from DB or custom user inputs.
- Validates input values, bounds, and scenario configurations.
- Calculates absolute and percentage changes in EAL, VaR-95%, and CVaR-95%.
- Guarantees original input immutability and reproducibility.
"""

from __future__ import annotations

import copy
import logging
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import Assessment, Control
from backend.app.engine.stress import (
    STANDARD_SCENARIO_TYPES,
    run_stress_suite,
    run_single_stress_scenario,
    _build_default_scenarios,
)

logger = logging.getLogger(__name__)


def execute_stress_tests(
    db: Session | None = None,
    assessment_id: int | None = None,
    lef: float | None = None,
    lm_mean: float | None = None,
    lm_std: float | None = None,
    controls: list[dict[str, Any]] | None = None,
    scenarios: list[dict[str, Any]] | None = None,
    iterations: int = 10_000,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Execute a stress-testing run for cyber risk decision support.

    Parameters
    ----------
    db : Session, optional
        SQLAlchemy database session.
    assessment_id : int, optional
        ID of an existing Assessment record to load baseline parameters from.
    lef : float, optional
        Loss Event Frequency override (0.0 to 1.0).
    lm_mean : float, optional
        Mean loss magnitude override ($).
    lm_std : float, optional
        Lognormal sigma override (>= 0). Default: 1.0.
    controls : list[dict], optional
        List of candidate or applied controls with 'id', 'name', 'effectiveness'.
    scenarios : list[dict], optional
        Configurations of stress scenarios to run. If omitted, default PRD scenarios run.
    iterations : int, optional
        Number of Monte Carlo simulation runs (default: 10,000).
    seed : int, optional
        Random seed for reproducible results (default: 42).

    Returns
    -------
    dict
        Structured stress test response with baseline metrics, scenario outcomes,
        deltas, summary, and warnings.
    """
    logger.info(
        "Initiating stress testing run: assessment_id=%s, lef=%s, lm_mean=%s, seed=%s",
        assessment_id,
        lef,
        lm_mean,
        seed,
    )

    # 1. Resolve baseline risk parameters (from DB assessment or direct input)
    resolved_lef: float
    resolved_lm_mean: float
    resolved_lm_std: float

    if assessment_id is not None:
        if db is None:
            raise ValueError("Database session required when assessment_id is specified.")
        assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
        if assessment is None:
            raise LookupError(f"Assessment with ID {assessment_id} not found in database.")

        resolved_lef = float(assessment.lef) if lef is None else float(lef)
        resolved_lm_mean = float(assessment.lm_mean) if lm_mean is None else float(lm_mean)
        resolved_lm_std = float(assessment.lm_std) if lm_std is None else float(lm_std)
    else:
        if lef is None or lm_mean is None:
            # Check if there is a latest assessment in DB to fall back to
            if db is not None:
                latest = db.query(Assessment).order_by(Assessment.id.desc()).first()
                if latest is not None:
                    resolved_lef = float(latest.lef) if lef is None else float(lef)
                    resolved_lm_mean = float(latest.lm_mean) if lm_mean is None else float(lm_mean)
                    resolved_lm_std = float(latest.lm_std) if lm_std is None else (1.0 if lm_std is None else float(lm_std))
                else:
                    return {
                        "baseline_metrics": {
                            "eal": 0.0,
                            "var_95": 0.0,
                            "cvar_95": 0.0,
                            "effective_lef": 0.0,
                            "effective_lm_mean": 0.0,
                            "nominal_lef": 0.0,
                            "nominal_lm_mean": 0.0,
                            "iterations": iterations,
                            "seed": seed,
                        },
                        "scenarios": [],
                        "summary": {
                            "baseline_eal": 0.0,
                            "worst_case_scenario": None,
                            "max_eal_increase": 0.0,
                            "max_cvar_increase": 0.0,
                            "total_scenarios_evaluated": 0,
                        },
                        "warnings": [
                            "No baseline assessment found in database. Run Monte Carlo simulation in Risk Analysis first to establish baseline financial exposure."
                        ],
                    }
            else:
                raise ValueError("Both 'lef' and 'lm_mean' must be supplied when no assessment_id is provided.")
        else:
            resolved_lef = float(lef)
            resolved_lm_mean = float(lm_mean)
            resolved_lm_std = 1.0 if lm_std is None else float(lm_std)

    # 2. Input validation
    if not (0.0 <= resolved_lef <= 1.0):
        raise ValueError(f"LEF must be between 0.0 and 1.0; got {resolved_lef}")
    if resolved_lm_mean <= 0:
        raise ValueError(f"LM mean must be strictly positive; got {resolved_lm_mean}")
    if resolved_lm_std < 0:
        raise ValueError(f"LM std must be non-negative; got {resolved_lm_std}")
    if iterations < 100 or iterations > 100_000:
        raise ValueError(f"Iterations must be between 100 and 100,000; got {iterations}")

    # 3. Resolve controls
    safe_controls: list[dict[str, Any]] = []
    if controls is not None:
        safe_controls = copy.deepcopy(controls)
    elif db is not None:
        db_controls = db.query(Control).all()
        safe_controls = [
            {
                "id": c.id,
                "name": c.name,
                "cost": float(c.cost),
                "effectiveness": float(c.effectiveness),
            }
            for c in db_controls
        ]

    # Validate controls
    for c in safe_controls:
        eff = float(c.get("effectiveness", 0.0))
        if eff < 0.0 or eff > 1.0:
            raise ValueError(f"Control effectiveness for '{c.get('name', c.get('id'))}' must be between 0.0 and 1.0; got {eff}")

    # 4. Validate scenarios configuration
    validated_scenarios: list[dict[str, Any]] | None = None
    if scenarios:
        validated_scenarios = []
        for s in scenarios:
            st = str(s.get("scenario_type", "")).lower().strip()
            if not st:
                raise ValueError("Every scenario configuration must include a non-empty 'scenario_type'.")
            if st not in STANDARD_SCENARIO_TYPES:
                raise ValueError(
                    f"Unsupported scenario type '{st}'. Supported types: {sorted(list(STANDARD_SCENARIO_TYPES))}"
                )

            # Check multipliers if present
            if "frequency_multiplier" in s and s["frequency_multiplier"] is not None:
                fm = float(s["frequency_multiplier"])
                if fm <= 0:
                    raise ValueError(f"frequency_multiplier must be > 0; got {fm}")

            if "effectiveness_multiplier" in s and s["effectiveness_multiplier"] is not None:
                em = float(s["effectiveness_multiplier"])
                if not (0.0 <= em <= 1.0):
                    raise ValueError(f"effectiveness_multiplier must be in [0.0, 1.0]; got {em}")

            if "severity_multiplier" in s and s["severity_multiplier"] is not None:
                sm = float(s["severity_multiplier"])
                if sm <= 0:
                    raise ValueError(f"severity_multiplier must be > 0; got {sm}")

            validated_scenarios.append(copy.deepcopy(s))

    # 5. Execute stress suite via pure math engine
    try:
        results = run_stress_suite(
            baseline_lef=resolved_lef,
            baseline_lm_mean=resolved_lm_mean,
            baseline_lm_std=resolved_lm_std,
            controls=safe_controls,
            scenarios=validated_scenarios,
            iterations=iterations,
            seed=seed,
        )
        return results
    except Exception as exc:
        logger.error("Stress testing simulation execution failed: %s", exc, exc_info=True)
        raise RuntimeError(f"Stress testing simulation failed: {exc}") from exc

