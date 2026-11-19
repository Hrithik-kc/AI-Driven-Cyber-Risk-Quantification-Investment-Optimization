"""Unit tests for ML model drift engine (FR-24)."""

import numpy as np
import pytest
from backend.app.engine.ml_drift import calculate_psi, calculate_ks_test, evaluate_dataset_drift


def test_calculate_psi_stable():
    """Verify PSI is near zero for identical or closely matched distributions."""
    rng = np.random.default_rng(42)
    expected = rng.normal(5.0, 1.0, 1000)
    actual = rng.normal(5.0, 1.0, 1000)

    psi, bins = calculate_psi(expected, actual, num_bins=10)
    assert psi < 0.10, f"Expected PSI < 0.10 for stable distribution, got {psi}"
    assert len(bins) == 10


def test_calculate_psi_drift():
    """Verify PSI detects significant drift when mean shifts substantially."""
    rng = np.random.default_rng(42)
    expected = rng.normal(2.0, 0.5, 1000)
    actual = rng.normal(8.0, 0.5, 1000)  # Significant shift

    psi, bins = calculate_psi(expected, actual, num_bins=10)
    assert psi >= 0.25, f"Expected significant drift (PSI >= 0.25), got {psi}"


def test_calculate_ks_test():
    """Verify KS test detects statistical shift."""
    rng = np.random.default_rng(42)
    exp = rng.uniform(0.0, 10.0, 500)
    act = rng.uniform(7.0, 10.0, 500)  # Skewed actuals

    ks_res = calculate_ks_test(exp, act)
    assert ks_res["is_drift_detected"] is True
    assert ks_res["p_value"] < 0.05
    assert ks_res["ks_statistic"] > 0.3


def test_evaluate_dataset_drift_comprehensive():
    """Verify evaluate_dataset_drift flags features, predictions, and degradation."""
    base_feats = {
        "cvss_score": [5.0, 6.0, 7.0, 8.0, 9.0] * 20,
        "is_kev": [0, 0, 0, 1, 0] * 20,
        "age_in_days": [30, 60, 90, 120, 150] * 20,
    }
    # Current features with shifted cvss_score
    curr_feats = {
        "cvss_score": [9.0, 9.5, 9.8, 9.9, 10.0] * 20,
        "is_kev": [1, 1, 1, 1, 0] * 20,
        "age_in_days": [30, 60, 90, 120, 150] * 20,
    }

    base_preds = [0.2, 0.3, 0.4, 0.5, 0.6] * 20
    curr_preds = [0.8, 0.85, 0.9, 0.92, 0.95] * 20

    res = evaluate_dataset_drift(
        baseline_features=base_feats,
        current_features=curr_feats,
        baseline_predictions=base_preds,
        current_predictions=curr_preds,
    )

    assert res["overall_status"] in ("warning", "critical")
    assert res["max_psi"] >= 0.10
    assert "cvss_score" in res["feature_drift"]
    assert "prediction_drift" in res
    assert res["prediction_drift"]["status"] in ("warning", "critical")

