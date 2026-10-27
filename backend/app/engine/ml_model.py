"""
ML Model — RandomForestRegressor for predicting Loss Event Frequency (LEF).

Pure calculation logic.  No FastAPI / SQLAlchemy imports allowed here.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import RandomForestRegressor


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
        lef : float 0.0–1.0  (probability of exploitation per year)

    The synthetic label is derived from a plausible heuristic:
        base   = cvss / 10
        kev    ⇒ +0.2 boost
        age    ⇒ slight increase (older vulns may have public exploits)
        noise  ⇒ small Gaussian jitter
    The result is clipped to [0, 1].
    """
    rng = np.random.default_rng(seed)

    cvss_score = rng.uniform(0.0, 10.0, n_samples)
    is_kev = rng.integers(0, 2, n_samples)  # 0 or 1
    age_in_days = rng.integers(0, 3651, n_samples)

    # --- Synthetic LEF label ---
    base = cvss_score / 10.0                       # 0.0–1.0
    kev_boost = is_kev * 0.2                       # 0 or 0.2
    age_factor = (age_in_days / 3650.0) * 0.1      # 0.0–0.1
    noise = rng.normal(0, 0.05, n_samples)          # small jitter

    lef = np.clip(base + kev_boost + age_factor + noise, 0.0, 1.0)

    X = np.column_stack([cvss_score, is_kev, age_in_days])
    return X, lef


def train_model(
    n_samples: int = 500,
    seed: int = 42,
) -> RandomForestRegressor:
    """Train a RandomForestRegressor on synthetic data and return it.

    Returns
    -------
    sklearn.ensemble.RandomForestRegressor
        A fitted model ready for inference via ``model.predict(X)``.
    """
    X, y = _generate_training_data(n_samples=n_samples, seed=seed)

    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=10,
        random_state=seed,
    )
    model.fit(X, y)
    return model


def predict_lef(
    model: RandomForestRegressor,
    cvss_score: float,
    is_kev: int,
    age_in_days: int,
) -> float:
    """Predict LEF for a single vulnerability.

    Parameters
    ----------
    model : RandomForestRegressor
        A fitted model (from ``train_model``).
    cvss_score : float
        CVSS v3 base score (0.0–10.0).
    is_kev : int
        1 if the CVE is in the CISA KEV catalog, 0 otherwise.
    age_in_days : int
        Days since the CVE was published.

    Returns
    -------
    float
        Predicted LEF clipped to [0.0, 1.0].
    """
    X = np.array([[cvss_score, is_kev, age_in_days]])
    prediction = model.predict(X)[0]
    return float(np.clip(prediction, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  ML Model - LEF Prediction (RandomForestRegressor)")
    print("=" * 60)

    model = train_model()
    print("  Model trained on 500 synthetic samples.\n")

    test_cases = [
        {"cvss_score": 9.8, "is_kev": 1, "age_in_days": 30},
        {"cvss_score": 7.5, "is_kev": 0, "age_in_days": 365},
        {"cvss_score": 4.0, "is_kev": 0, "age_in_days": 1000},
        {"cvss_score": 2.0, "is_kev": 0, "age_in_days": 10},
    ]

    for tc in test_cases:
        lef = predict_lef(model, **tc)
        print(
            f"  CVSS={tc['cvss_score']:>4.1f}  KEV={tc['is_kev']}  "
            f"Age={tc['age_in_days']:>4d}d  =>  LEF={lef:.4f}"
        )
