"""
ML Model — RandomForestRegressor for predicting Loss Event Frequency (LEF).

Pure calculation logic. No FastAPI / SQLAlchemy imports allowed here.
Per PRD v2.1 Section 5.2:
- Clear single prediction target: Loss Event Frequency (LEF), the estimated
  annual probability of exploitation (0.0 to 1.0).
- Transparent features: cvss_score (0.0–10.0), is_kev (0 or 1), age_in_days.
- Held-out evaluation metrics reported (R², MAE, RMSE).
- Feature importances and driver explanations exposed for explainability (FR-09).
- Explicit disclaimer: estimates are for decision support and do not guarantee
  future incidents.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split


FEATURE_NAMES = ["cvss_score", "is_kev", "age_in_days"]
MODEL_VERSION = "1.0.0-rf"
MODEL_NAME = "Vulnerability-LEF-RandomForestRegressor"
DISCLAIMER = (
    "Model output is an illustrative decision-support estimate based on CVSS severity, "
    "CISA KEV catalog presence, and vulnerability publication age. It does not represent "
    "a verified guarantee of compromise or real-world loss."
)


def _generate_training_data(
    n_samples: int = 500,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Generate synthetic labelled data for LEF prediction.

    Features (per row):
        0 – cvss_score   : float  0.0–10.0
        1 – is_kev       : int    0 or 1
        2 – age_in_days  : int    0–3650 (~10 years)

    Target:
        lef : float 0.0–1.0  (annual probability of exploitation)

    The synthetic label is derived from a plausible heuristic:
        base   = cvss / 10
        kev    => +0.2 boost
        age    => slight increase (older vulns may have public exploits)
        noise  => small Gaussian jitter
    The result is clipped to [0, 1].
    """
    rng = np.random.default_rng(seed)

    cvss_score = rng.uniform(0.0, 10.0, n_samples)
    is_kev = rng.integers(0, 2, n_samples)
    age_in_days = rng.integers(0, 3651, n_samples)

    # Heuristic target calculation
    base = cvss_score / 10.0
    kev_boost = is_kev * 0.20
    age_factor = (age_in_days / 3650.0) * 0.10
    noise = rng.normal(0, 0.04, n_samples)

    lef = np.clip(base + kev_boost + age_factor + noise, 0.0, 1.0)
    X = np.column_stack([cvss_score, is_kev, age_in_days])
    return X, lef


def train_model(
    n_samples: int = 500,
    seed: int = 42,
) -> tuple[RandomForestRegressor, dict[str, float], dict[str, float]]:
    """Train a RandomForestRegressor on synthetic data with held-out evaluation.

    Returns
    -------
    tuple of:
        model : RandomForestRegressor
            Fitted regression model.
        metrics : dict
            Held-out evaluation metrics: {'r2': ..., 'mae': ..., 'rmse': ...}.
        importances : dict
            Relative importance of each feature.
    """
    X, y = _generate_training_data(n_samples=n_samples, seed=seed)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=seed
    )

    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=10,
        random_state=seed,
    )
    model.fit(X_train, y_train)

    # Evaluate on held-out test split
    y_pred = model.predict(X_test)
    metrics = {
        "r2": round(float(r2_score(y_test, y_pred)), 4),
        "mae": round(float(mean_absolute_error(y_test, y_pred)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 4),
        "test_samples": len(y_test),
        "train_samples": len(y_train),
    }

    importances = {
        feat: round(float(imp), 4)
        for feat, imp in zip(FEATURE_NAMES, model.feature_importances_)
    }

    return model, metrics, importances


def predict_lef(
    model: RandomForestRegressor,
    cvss_score: float,
    is_kev: int | bool,
    age_in_days: int,
) -> float:
    """Predict annual Loss Event Frequency (LEF) for a single vulnerability.

    Parameters
    ----------
    model : RandomForestRegressor
        Fitted model.
    cvss_score : float
        CVSS v3 base score (0.0 to 10.0).
    is_kev : int or bool
        True (or 1) if present in CISA Known Exploited Vulnerabilities catalog.
    age_in_days : int
        Days elapsed since disclosure/publication.

    Returns
    -------
    float
        Predicted annual exploitation frequency bounded in [0.0, 1.0].
    """
    kev_val = 1 if is_kev else 0
    cvss_clamped = max(0.0, min(10.0, float(cvss_score)))
    age_clamped = max(0, int(age_in_days))

    X = np.array([[cvss_clamped, kev_val, age_clamped]])
    prediction = model.predict(X)[0]
    return round(float(np.clip(prediction, 0.0, 1.0)), 4)


def _classify_risk_level(lef: float) -> str:
    """Classify LEF into human-interpretable severity bands."""
    if lef >= 0.70:
        return "Critical"
    elif lef >= 0.40:
        return "High"
    elif lef >= 0.25:
        return "Medium"
    else:
        return "Low"


def _explain_drivers(
    cvss_score: float,
    is_kev: bool | int,
    age_in_days: int,
    importances: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Provide explainable feature contributions (FR-09: Risk Drivers)."""
    return {
        "cvss_driver": {
            "score": round(cvss_score, 1),
            "contribution_pct": round((cvss_score / 10.0) * 100, 1),
            "detail": f"CVSS {cvss_score:.1f}/10 base technical severity",
        },
        "kev_driver": {
            "is_exploited": bool(is_kev),
            "detail": (
                "Confirmed active in-the-wild exploitation (+20% threat boost)"
                if is_kev
                else "No active exploitation documented in CISA KEV"
            ),
        },
        "age_driver": {
            "age_in_days": age_in_days,
            "detail": f"Disclosed {age_in_days} days ago",
        },
        "feature_importances": importances or {},
    }


def predict_batch(
    model: RandomForestRegressor,
    findings: list[dict[str, Any]],
    feature_importances: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Predict LEF for multiple vulnerabilities and compute aggregate portfolio risk."""
    predictions: list[dict[str, Any]] = []
    lef_values: list[float] = []

    for item in findings:
        cve_id = item.get("cve_id") or "UNKNOWN"
        cvss = float(item.get("cvss_score", 5.0))
        is_kev = bool(item.get("is_kev", False))
        age = int(item.get("age_in_days", 30))

        predicted = predict_lef(model, cvss_score=cvss, is_kev=is_kev, age_in_days=age)
        risk_level = _classify_risk_level(predicted)
        drivers = _explain_drivers(cvss, is_kev, age, feature_importances)

        predictions.append({
            "cve_id": cve_id,
            "cvss_score": round(cvss, 1),
            "is_kev": is_kev,
            "age_in_days": age,
            "predicted_lef": predicted,
            "risk_level": risk_level,
            "risk_drivers": drivers,
            "model_version": MODEL_VERSION,
            "disclaimer": DISCLAIMER,
        })
        lef_values.append(predicted)

    # Compute portfolio summary statistics
    count = len(predictions)
    if count > 0:
        mean_lef = round(float(np.mean(lef_values)), 4)
        max_lef = round(float(np.max(lef_values)), 4)
        critical_count = sum(1 for p in predictions if p["risk_level"] == "Critical")
        high_count = sum(1 for p in predictions if p["risk_level"] == "High")
        medium_count = sum(1 for p in predictions if p["risk_level"] == "Medium")
        low_count = sum(1 for p in predictions if p["risk_level"] == "Low")
    else:
        mean_lef = 0.0
        max_lef = 0.0
        critical_count = high_count = medium_count = low_count = 0

    return {
        "predictions": predictions,
        "summary": {
            "count": count,
            "mean_lef": mean_lef,
            "max_lef": max_lef,
            "critical_count": critical_count,
            "high_count": high_count,
            "medium_count": medium_count,
            "low_count": low_count,
        },
        "model_version": MODEL_VERSION,
        "disclaimer": DISCLAIMER,
    }


def get_model_metadata(
    metrics: dict[str, float] | None = None,
    importances: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return model specification, version, features, and PRD disclaimer."""
    return {
        "model_name": MODEL_NAME,
        "version": MODEL_VERSION,
        "algorithm": "RandomForestRegressor(n_estimators=100, max_depth=10)",
        "target": "Loss Event Frequency (LEF) ∈ [0.0, 1.0]",
        "features": FEATURE_NAMES,
        "metrics": metrics or {},
        "feature_importances": importances or {},
        "disclaimer": DISCLAIMER,
    }
