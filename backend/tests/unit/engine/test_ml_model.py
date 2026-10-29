"""
Unit tests for the Machine Learning LEF Prediction Model (FR-08, FR-09).

Tests follow AGENTS.md rules:
- Hand-calculated and bounded properties for pure engine logic.
- Verifies prediction bounds (LEF in [0.0, 1.0]).
- Verifies monotonic relationships: higher CVSS produces higher LEF; KEV flag produces higher LEF.
- Verifies held-out evaluation metrics and feature importance generation.
- Never claim validated actual loss or unverified precision.
"""

import pytest
import numpy as np

from backend.app.engine.ml_model import (
    train_model,
    predict_lef,
    predict_batch,
    get_model_metadata,
    _generate_training_data,
)


def test_generate_training_data_shapes_and_bounds():
    """Verify generated synthetic training data has expected shape and valid ranges."""
    X, y = _generate_training_data(n_samples=200, seed=123)

    assert X.shape == (200, 3)
    assert y.shape == (200,)

    # CVSS score in [0, 10]
    assert np.all(X[:, 0] >= 0.0) and np.all(X[:, 0] <= 10.0)

    # is_kev in {0, 1}
    assert set(np.unique(X[:, 1])).issubset({0, 1})

    # age_in_days >= 0
    assert np.all(X[:, 2] >= 0)

    # Target LEF must strictly lie within [0.0, 1.0]
    assert np.all(y >= 0.0) and np.all(y <= 1.0)


def test_train_model_performance_and_metadata():
    """Verify that model trains and achieves reasonable held-out accuracy on the target heuristic."""
    model, metrics, importances = train_model(n_samples=500, seed=42)

    assert model is not None
    assert "r2" in metrics
    assert "mae" in metrics
    assert "rmse" in metrics

    # The synthetic label heuristic is learnable by a 100-tree forest: R^2 should be > 0.70
    assert metrics["r2"] > 0.70
    assert metrics["mae"] < 0.15

    # Features: cvss_score, is_kev, age_in_days
    assert "cvss_score" in importances
    assert "is_kev" in importances
    assert "age_in_days" in importances

    # CVSS score should be the dominant or major driver
    assert importances["cvss_score"] > 0.30


def test_predict_lef_bounds_and_clipping():
    """Verify predict_lef clips output strictly to [0.0, 1.0]."""
    model, _, _ = train_model(n_samples=300, seed=42)

    # Extreme high input
    high_lef = predict_lef(model, cvss_score=10.0, is_kev=1, age_in_days=3650)
    assert 0.0 <= high_lef <= 1.0
    assert high_lef > 0.8  # Critical vulnerability should yield high LEF

    # Extreme low input
    low_lef = predict_lef(model, cvss_score=0.0, is_kev=0, age_in_days=0)
    assert 0.0 <= low_lef <= 1.0
    assert low_lef < 0.25  # Zero CVSS should yield low LEF


def test_predict_lef_monotonicity_cvss():
    """Higher CVSS score should result in a higher or equal predicted LEF."""
    model, _, _ = train_model(n_samples=400, seed=42)

    lef_low = predict_lef(model, cvss_score=3.0, is_kev=0, age_in_days=100)
    lef_med = predict_lef(model, cvss_score=6.5, is_kev=0, age_in_days=100)
    lef_high = predict_lef(model, cvss_score=9.5, is_kev=0, age_in_days=100)

    assert lef_low < lef_med < lef_high


def test_predict_lef_kev_boost():
    """A vulnerability flagged in CISA KEV should have higher LEF than non-KEV with identical attributes."""
    model, _, _ = train_model(n_samples=400, seed=42)

    lef_non_kev = predict_lef(model, cvss_score=7.5, is_kev=0, age_in_days=200)
    lef_kev = predict_lef(model, cvss_score=7.5, is_kev=1, age_in_days=200)

    assert lef_kev > lef_non_kev
    # The KEV boost should add at least ~0.10 probability
    assert (lef_kev - lef_non_kev) >= 0.08


def test_predict_batch_structure_and_aggregates():
    """Verify predict_batch formats findings, assigns risk levels, and calculates summary metrics."""
    model, _, importances = train_model(n_samples=300, seed=42)

    findings = [
        {"cve_id": "CVE-2024-0001", "cvss_score": 9.8, "is_kev": 1, "age_in_days": 45},
        {"cve_id": "CVE-2024-0002", "cvss_score": 5.0, "is_kev": 0, "age_in_days": 180},
        {"cve_id": "CVE-2024-0003", "cvss_score": 2.1, "is_kev": 0, "age_in_days": 10},
    ]

    result = predict_batch(model, findings, feature_importances=importances)

    assert "predictions" in result
    assert "summary" in result
    assert len(result["predictions"]) == 3

    p1 = result["predictions"][0]
    assert p1["cve_id"] == "CVE-2024-0001"
    assert p1["risk_level"] in ("High", "Critical")
    assert 0.0 <= p1["predicted_lef"] <= 1.0
    assert "risk_drivers" in p1

    summary = result["summary"]
    assert summary["count"] == 3
    assert summary["mean_lef"] > 0.0
    assert summary["max_lef"] >= summary["mean_lef"]


def test_get_model_metadata():
    """Verify model metadata returns transparent documentation and disclaimers per PRD."""
    meta = get_model_metadata()

    assert "model_name" in meta
    assert "version" in meta
    assert "algorithm" in meta
    assert "features" in meta
    assert "disclaimer" in meta
    assert "decision-support" in meta["disclaimer"].lower()
