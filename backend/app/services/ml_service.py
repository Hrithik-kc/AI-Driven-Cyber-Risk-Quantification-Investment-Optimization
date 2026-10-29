"""
ML Service — Orchestration layer for Loss Event Frequency (LEF) inference.

Coordinates between API requests, model caching, and the pure calculation engine.
"""

from __future__ import annotations

from typing import Any
from sklearn.ensemble import RandomForestRegressor

from backend.app.engine.ml_model import (
    train_model,
    predict_lef,
    predict_batch,
    get_model_metadata,
    _classify_risk_level,
    _explain_drivers,
    MODEL_VERSION,
    DISCLAIMER,
)

# In-memory singleton cache so model is trained once on demand
_CACHED_MODEL: RandomForestRegressor | None = None
_CACHED_METRICS: dict[str, float] = {}
_CACHED_IMPORTANCES: dict[str, float] = {}


def _get_or_train_model() -> tuple[RandomForestRegressor, dict[str, float], dict[str, float]]:
    """Retrieve or train the singleton model instance."""
    global _CACHED_MODEL, _CACHED_METRICS, _CACHED_IMPORTANCES
    if _CACHED_MODEL is None:
        _CACHED_MODEL, _CACHED_METRICS, _CACHED_IMPORTANCES = train_model(
            n_samples=500, seed=42
        )
    return _CACHED_MODEL, _CACHED_METRICS, _CACHED_IMPORTANCES


def predict_single_vulnerability(
    cvss_score: float,
    is_kev: bool = False,
    age_in_days: int = 30,
    cve_id: str | None = None,
) -> dict[str, Any]:
    """Orchestrate single vulnerability LEF prediction."""
    model, _, importances = _get_or_train_model()

    predicted = predict_lef(
        model=model,
        cvss_score=cvss_score,
        is_kev=is_kev,
        age_in_days=age_in_days,
    )
    risk_level = _classify_risk_level(predicted)
    drivers = _explain_drivers(cvss_score, is_kev, age_in_days, importances)

    return {
        "cve_id": cve_id or "UNKNOWN",
        "cvss_score": round(cvss_score, 1),
        "is_kev": is_kev,
        "age_in_days": age_in_days,
        "predicted_lef": predicted,
        "risk_level": risk_level,
        "risk_drivers": drivers,
        "model_version": MODEL_VERSION,
        "disclaimer": DISCLAIMER,
    }


def predict_vulnerabilities_batch(
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Orchestrate batch vulnerability LEF prediction and portfolio aggregation."""
    model, _, importances = _get_or_train_model()
    return predict_batch(
        model=model,
        findings=findings,
        feature_importances=importances,
    )


def get_model_info() -> dict[str, Any]:
    """Retrieve model specifications, performance metrics, and limitations."""
    _, metrics, importances = _get_or_train_model()
    return get_model_metadata(metrics=metrics, importances=importances)
