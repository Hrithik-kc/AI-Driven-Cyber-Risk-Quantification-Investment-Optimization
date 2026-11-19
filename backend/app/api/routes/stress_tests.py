"""
Stress testing API routes (FR-27).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.stress import (
    StressTestRunRequest,
    StressTestRunResponse,
)
from backend.app.services.stress_testing_service import execute_stress_tests

logger = logging.getLogger(__name__)

router = APIRouter(tags=["stress-tests"])


@router.post(
    "/api/stress-tests/run",
    response_model=StressTestRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Run cyber risk stress testing suite (FR-27)",
    description=(
        "Simulate adverse cyber conditions (increased threat frequency, reduced control effectiveness, "
        "increased loss severity, combined stress, or control failure) and compare to baseline EAL and VaR/CVaR."
    ),
)
@router.post(
    "/api/scenarios/simulate",
    response_model=StressTestRunResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
@router.post(
    "/scenarios/simulate",
    response_model=StressTestRunResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def run_stress_tests_endpoint(
    request: StressTestRunRequest,
    db: Session = Depends(get_db),
) -> StressTestRunResponse:
    """Execute a stress testing evaluation across requested or default adverse scenarios."""
    # Convert Pydantic control objects to dicts if present
    controls_dict_list: list[dict[str, Any]] | None = None
    if request.controls is not None:
        controls_dict_list = [c.model_dump() for c in request.controls]

    # Convert Pydantic scenario configs to dicts if present
    scenarios_dict_list: list[dict[str, Any]] | None = None
    if request.scenarios is not None:
        scenarios_dict_list = [s.model_dump(exclude_unset=True) for s in request.scenarios]

    try:
        results = execute_stress_tests(
            db=db,
            assessment_id=request.assessment_id,
            lef=request.lef,
            lm_mean=request.lm_mean,
            lm_std=request.lm_std,
            controls=controls_dict_list,
            scenarios=scenarios_dict_list,
            iterations=request.iterations,
            seed=request.seed,
        )
        return StressTestRunResponse(**results)
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.error("Unhandled error running stress tests: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Stress testing execution failed: {type(exc).__name__}: {str(exc)}",
        ) from exc

