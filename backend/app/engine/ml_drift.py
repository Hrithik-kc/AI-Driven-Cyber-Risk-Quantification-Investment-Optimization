"""ML Model Drift Calculation Engine (FR-24).

Calculates Population Stability Index (PSI), Kolmogorov-Smirnov (KS) statistics,
target prediction distribution shift, and performance degradation.
Pure calculation logic: no FastAPI or SQLAlchemy dependencies.
"""

from __future__ import annotations

import math
from typing import Any
import numpy as np
from scipy import stats
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def calculate_psi(
    expected: np.ndarray | list[float],
    actual: np.ndarray | list[float],
    num_bins: int = 10,
    epsilon: float = 1e-4,
) -> tuple[float, list[dict[str, Any]]]:
    """Calculate Population Stability Index (PSI) between expected and actual distributions.

    Rules per PRD v2.1:
    - PSI < 0.10: No significant drift (stable)
    - 0.10 <= PSI < 0.25: Moderate drift (warning)
    - PSI >= 0.25: Significant drift (critical)
    """
    exp = np.asarray(expected, dtype=float)
    act = np.asarray(actual, dtype=float)

    if len(exp) == 0 or len(act) == 0:
        return 0.0, []

    # Check if binary/categorical (e.g. is_kev or discrete codes)
    unique_vals = np.union1d(np.unique(exp), np.unique(act))
    if len(unique_vals) <= 2:
        bin_records = []
        total_psi = 0.0
        for val in unique_vals:
            exp_prop = float(np.sum(exp == val)) / len(exp)
            act_prop = float(np.sum(act == val)) / len(act)

            # Prevent div by zero
            exp_prop = max(exp_prop, epsilon)
            act_prop = max(act_prop, epsilon)

            bin_psi = (act_prop - exp_prop) * math.log(act_prop / exp_prop)
            total_psi += bin_psi
            bin_records.append({
                "bin_label": f"Category {val:g}",
                "expected_pct": round(exp_prop * 100.0, 2),
                "actual_pct": round(act_prop * 100.0, 2),
                "psi": round(bin_psi, 4),
            })
        return float(round(total_psi, 4)), bin_records

    # Handle zero-variance continuous feature in baseline
    if np.ptp(exp) == 0:
        act_min, act_max = float(np.min(act)), float(np.max(act))
        exp_val = float(exp[0])
        overall_min = min(exp_val, act_min)
        overall_max = max(exp_val, act_max)
        if overall_min == overall_max:
            bin_edges = np.array([overall_min - 1.0, overall_max + 1.0])
        else:
            bin_edges = np.linspace(overall_min - 1e-4, overall_max + 1e-4, num_bins + 1)
    else:
        # Continuous feature: create quantile bin edges from expected distribution
        percentiles = np.linspace(0, 100, num_bins + 1)
        bin_edges = np.percentile(exp, percentiles)

        # Ensure strictly increasing edges by adding tiny jitter if needed
        for i in range(1, len(bin_edges)):
            if bin_edges[i] <= bin_edges[i - 1]:
                bin_edges[i] = bin_edges[i - 1] + 1e-5

        # Extend lowest and highest to cover full actual range
        bin_edges[0] = min(bin_edges[0], float(np.min(act))) - 1e-5
        bin_edges[-1] = max(bin_edges[-1], float(np.max(act))) + 1e-5

    exp_counts, _ = np.histogram(exp, bins=bin_edges)
    act_counts, _ = np.histogram(act, bins=bin_edges)

    exp_total = len(exp)
    act_total = len(act)

    total_psi = 0.0
    bin_records = []

    for i in range(len(exp_counts)):
        p_exp = max(float(exp_counts[i]) / exp_total, epsilon)
        p_act = max(float(act_counts[i]) / act_total, epsilon)

        bin_psi = (p_act - p_exp) * math.log(p_act / p_exp)
        total_psi += bin_psi

        bin_records.append({
            "bin_index": i + 1,
            "min_val": round(float(bin_edges[i]), 3),
            "max_val": round(float(bin_edges[i + 1]), 3),
            "expected_count": int(exp_counts[i]),
            "actual_count": int(act_counts[i]),
            "expected_pct": round(p_exp * 100.0, 2),
            "actual_pct": round(p_act * 100.0, 2),
            "psi": round(bin_psi, 4),
        })

    return float(round(total_psi, 4)), bin_records


def calculate_ks_test(
    expected: np.ndarray | list[float],
    actual: np.ndarray | list[float],
) -> dict[str, Any]:
    """Execute two-sample Kolmogorov-Smirnov test to detect distribution drift."""
    exp = np.asarray(expected, dtype=float)
    act = np.asarray(actual, dtype=float)

    if len(exp) == 0 or len(act) == 0:
        return {"ks_statistic": 0.0, "p_value": 1.0, "is_drift_detected": False}

    res = stats.ks_2samp(exp, act)
    stat = float(res.statistic)
    p_val = float(res.pvalue)

    return {
        "ks_statistic": round(stat, 4),
        "p_value": round(p_val, 6),
        "is_drift_detected": bool(p_val < 0.05),
    }


def evaluate_dataset_drift(
    baseline_features: dict[str, list[float]],
    current_features: dict[str, list[float]],
    baseline_predictions: list[float] | None = None,
    current_predictions: list[float] | None = None,
    baseline_metrics: dict[str, float] | None = None,
    current_observed_labels: list[float] | None = None,
) -> dict[str, Any]:
    """Evaluate comprehensive drift across features, predictions, and model performance."""
    feature_drifts = {}
    max_psi = 0.0
    critical_features = []
    warning_features = []

    for feat_name, base_vals in baseline_features.items():
        if feat_name not in current_features:
            continue
        curr_vals = current_features[feat_name]

        psi_val, bin_breakdown = calculate_psi(base_vals, curr_vals)
        ks_res = calculate_ks_test(base_vals, curr_vals)

        if psi_val >= 0.25:
            drift_status = "critical"
            critical_features.append(feat_name)
        elif psi_val >= 0.10 or ks_res["is_drift_detected"]:
            drift_status = "warning"
            warning_features.append(feat_name)
        else:
            drift_status = "stable"

        max_psi = max(max_psi, psi_val)
        feature_drifts[feat_name] = {
            "psi": psi_val,
            "status": drift_status,
            "ks_statistic": ks_res["ks_statistic"],
            "ks_p_value": ks_res["p_value"],
            "ks_drift": ks_res["is_drift_detected"],
            "bins": bin_breakdown,
        }

    # Prediction drift
    prediction_drift = None
    if baseline_predictions and current_predictions:
        pred_psi, pred_bins = calculate_psi(baseline_predictions, current_predictions)
        pred_ks = calculate_ks_test(baseline_predictions, current_predictions)
        pred_status = "critical" if pred_psi >= 0.25 else ("warning" if pred_psi >= 0.10 or pred_ks["is_drift_detected"] else "stable")
        max_psi = max(max_psi, pred_psi)

        prediction_drift = {
            "target": "Loss Event Frequency (LEF)",
            "psi": pred_psi,
            "status": pred_status,
            "ks_statistic": pred_ks["ks_statistic"],
            "ks_p_value": pred_ks["p_value"],
            "ks_drift": pred_ks["is_drift_detected"],
            "mean_baseline_prediction": round(float(np.mean(baseline_predictions)), 4),
            "mean_current_prediction": round(float(np.mean(current_predictions)), 4),
        }

    # Performance degradation analysis if ground-truth labels provided
    performance = None
    if current_observed_labels and current_predictions and len(current_observed_labels) == len(current_predictions):
        y_true = np.asarray(current_observed_labels)
        y_pred = np.asarray(current_predictions)

        curr_r2 = float(r2_score(y_true, y_pred))
        curr_mae = float(mean_absolute_error(y_true, y_pred))
        curr_rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))

        base_r2 = baseline_metrics.get("r2", 0.85) if baseline_metrics else 0.85
        base_mae = baseline_metrics.get("mae", 0.05) if baseline_metrics else 0.05
        base_rmse = baseline_metrics.get("rmse", 0.07) if baseline_metrics else 0.07

        delta_r2 = round(base_r2 - curr_r2, 4)
        delta_mae = round(curr_mae - base_mae, 4)
        delta_rmse = round(curr_rmse - base_rmse, 4)

        degraded = bool(delta_r2 > 0.15 or delta_rmse > 0.05)

        performance = {
            "current_r2": round(curr_r2, 4),
            "current_mae": round(curr_mae, 4),
            "current_rmse": round(curr_rmse, 4),
            "baseline_r2": round(base_r2, 4),
            "baseline_mae": round(base_mae, 4),
            "baseline_rmse": round(base_rmse, 4),
            "delta_r2": delta_r2,
            "delta_mae": delta_mae,
            "delta_rmse": delta_rmse,
            "is_degraded": degraded,
        }

    # Determine overall status
    if critical_features or (prediction_drift and prediction_drift["status"] == "critical") or (performance and performance["is_degraded"]):
        overall_status = "critical"
        action = "Immediate model retraining recommended: significant input or target distribution shift observed."
    elif warning_features or (prediction_drift and prediction_drift["status"] == "warning"):
        overall_status = "warning"
        action = "Monitor closely; moderate distribution shift detected. Consider queuing model recalibration."
    else:
        overall_status = "stable"
        action = "Model and feature distributions remain stable within standard statistical tolerances."

    return {
        "overall_status": overall_status,
        "max_psi": round(max_psi, 4),
        "critical_features": critical_features,
        "warning_features": warning_features,
        "feature_drift": feature_drifts,
        "prediction_drift": prediction_drift,
        "performance_evaluation": performance,
        "recommendation": action,
    }

