"""ML Model Drift Service (FR-24).

Orchestrates drift evaluation between baseline training distribution and production
inference data, persists audit records to model_drift_evaluations, and provides
drift history and summary metrics.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any
import numpy as np
from sqlalchemy.orm import Session

from backend.app.models import ModelDriftRecord, VulnerabilityRecord
from backend.app.engine.ml_model import train_model, _generate_training_data, FEATURE_NAMES, MODEL_NAME, MODEL_VERSION
from backend.app.engine.ml_drift import evaluate_dataset_drift

# Module-level cache for baseline data and trained model
_BASELINE_CACHE: dict[str, Any] = {}


def _get_baseline() -> dict[str, Any]:
    """Retrieve or compute cached baseline training distributions and evaluation metrics."""
    if "features" in _BASELINE_CACHE:
        return _BASELINE_CACHE

    rf_model, metrics, _ = train_model(n_samples=500, seed=42)
    X_base, y_base = _generate_training_data(n_samples=500, seed=42)
    preds_base = rf_model.predict(X_base).tolist()

    _BASELINE_CACHE["model"] = rf_model
    _BASELINE_CACHE["metrics"] = metrics
    _BASELINE_CACHE["features"] = {
        "cvss_score": X_base[:, 0].tolist(),
        "is_kev": X_base[:, 1].tolist(),
        "age_in_days": X_base[:, 2].tolist(),
    }
    _BASELINE_CACHE["predictions"] = preds_base
    _BASELINE_CACHE["y_true"] = y_base.tolist()

    return _BASELINE_CACHE


def _serialize_drift_record(rec: ModelDriftRecord) -> dict[str, Any]:
    feat_drifts = {}
    if rec.feature_drift_scores:
        try:
            feat_drifts = json.loads(rec.feature_drift_scores)
        except Exception:
            feat_drifts = {}

    perf_metrics = {}
    if rec.performance_metrics:
        try:
            perf_metrics = json.loads(rec.performance_metrics)
        except Exception:
            perf_metrics = {}

    warns = []
    if rec.warnings:
        try:
            warns = json.loads(rec.warnings)
        except Exception:
            warns = []

    return {
        "id": rec.id,
        "evaluation_id": rec.eval_id,
        "model_name": MODEL_NAME,
        "model_version": rec.model_version,
        "status": rec.status,
        "drift_level": rec.drift_level,
        "drift_detected": rec.drift_detected,
        "max_psi": rec.prediction_drift_score,
        "sample_size": rec.sample_size,
        "evaluated_at": rec.evaluated_at.isoformat() if rec.evaluated_at else None,
        "feature_drifts": feat_drifts,
        "performance_metrics": perf_metrics,
        "warnings": warns,
        "recommendation": (
            "Model retraining recommended due to distribution shift."
            if rec.status in ("critical", "warning")
            else "Model is stable within tolerance thresholds."
        ),
    }


def evaluate_drift(
    db: Session,
    features_data: list[dict[str, Any]] | None = None,
    observed_labels: list[float] | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Execute a drift evaluation run and persist the result."""
    base = _get_baseline()
    model = base["model"]

    # 1. Collect current features
    curr_cvss: list[float] = []
    curr_kev: list[float] = []
    curr_age: list[float] = []

    if features_data and len(features_data) > 0:
        for item in features_data:
            curr_cvss.append(float(item.get("cvss_score", 5.0)))
            curr_kev.append(float(item.get("is_kev", 0.0)))
            curr_age.append(float(item.get("age_in_days", 30.0)))
    else:
        # Check database vulnerabilities
        db_vulns = db.query(VulnerabilityRecord).limit(200).all()
        if len(db_vulns) >= 10:
            for v in db_vulns:
                curr_cvss.append(float(v.cvss_score if v.cvss_score is not None else 5.0))
                curr_kev.append(1.0 if v.known_exploited else 0.0)
                # Compute approximate age or default to 45
                age = 45.0
                if getattr(v, "source_date", None):
                    src_dt = v.source_date
                    delta = (datetime.now(timezone.utc) - (src_dt if src_dt.tzinfo else src_dt.replace(tzinfo=timezone.utc))).days
                    age = max(1.0, float(delta))
                curr_age.append(age)
        else:
            # Fallback to simulated evaluation batch from current distribution
            rng = np.random.default_rng(1234)
            curr_cvss = rng.uniform(2.0, 9.5, 100).tolist()
            curr_kev = rng.integers(0, 2, 100).astype(float).tolist()
            curr_age = rng.integers(5, 1800, 100).astype(float).tolist()

    curr_features = {
        "cvss_score": curr_cvss,
        "is_kev": curr_kev,
        "age_in_days": curr_age,
    }

    # 2. Predict LEF on current features using model
    X_curr = np.column_stack([curr_cvss, curr_kev, curr_age])
    curr_predictions = model.predict(X_curr).tolist()

    # 3. Calculate drift metrics using pure engine
    eval_res = evaluate_dataset_drift(
        baseline_features=base["features"],
        current_features=curr_features,
        baseline_predictions=base["predictions"],
        current_predictions=curr_predictions,
        baseline_metrics=base["metrics"],
        current_observed_labels=observed_labels,
    )

    eval_id = f"DRIFT-{uuid.uuid4().hex[:8].upper()}"

    # 4. Persist to database
    rec = ModelDriftRecord(
        eval_id=eval_id,
        model_version=MODEL_VERSION,
        sample_size=len(curr_cvss),
        feature_drift_scores=json.dumps(eval_res["feature_drift"]),
        prediction_drift_score=eval_res["max_psi"],
        drift_detected=bool(eval_res["overall_status"] != "stable"),
        drift_level=eval_res["overall_status"],
        performance_metrics=json.dumps(eval_res["performance_evaluation"]) if eval_res["performance_evaluation"] else None,
        has_ground_truth=bool(observed_labels is not None and len(observed_labels) > 0),
        status=eval_res["overall_status"],
        warnings=json.dumps(eval_res["warning_features"] + eval_res["critical_features"]),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    serialized = _serialize_drift_record(rec)
    serialized["feature_drift_details"] = eval_res["feature_drift"]
    serialized["prediction_drift"] = eval_res.get("prediction_drift")
    serialized["recommendation"] = eval_res["recommendation"]
    return serialized


def get_latest_drift_status(db: Session) -> dict[str, Any]:
    """Retrieve the most recent model drift evaluation, or run an initial evaluation."""
    rec = db.query(ModelDriftRecord).order_by(ModelDriftRecord.evaluated_at.desc()).first()
    if rec is None:
        return evaluate_drift(db=db)
    return _serialize_drift_record(rec)


def list_drift_history(db: Session, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """List historical drift evaluations."""
    records = (
        db.query(ModelDriftRecord)
        .order_by(ModelDriftRecord.evaluated_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_serialize_drift_record(r) for r in records]


def get_drift_summary(db: Session) -> dict[str, Any]:
    """Aggregate drift metrics across evaluation runs."""
    total_evals = db.query(ModelDriftRecord).count()
    if total_evals == 0:
        latest = evaluate_drift(db=db)
        total_evals = 1
    else:
        latest = get_latest_drift_status(db=db)

    critical_count = db.query(ModelDriftRecord).filter(ModelDriftRecord.status == "critical").count()
    warning_count = db.query(ModelDriftRecord).filter(ModelDriftRecord.status == "warning").count()
    stable_count = db.query(ModelDriftRecord).filter(ModelDriftRecord.status == "stable").count()

    return {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "total_evaluations": total_evals,
        "current_status": latest["status"],
        "latest_max_psi": latest["max_psi"],
        "status_distribution": {
            "stable": stable_count,
            "warning": warning_count,
            "critical": critical_count,
        },
        "latest_evaluated_at": latest.get("evaluated_at"),
        "recommendation": latest.get("recommendation"),
    }
