#!/usr/bin/env python3
"""
CLI Script to train and evaluate the ML Loss Event Frequency (LEF) model.

Usage:
    python scripts/train_model.py
"""

import sys
from pathlib import Path

# Add project root to sys.path
_repo_root = Path(__file__).resolve().parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.app.engine.ml_model import train_model, predict_lef, get_model_metadata


def main():
    print("=" * 65)
    print("  Cyber Risk ML Model Training: Loss Event Frequency (LEF)")
    print("=" * 65)

    print("\n1. Training RandomForestRegressor on synthetic vulnerability dataset...")
    model, metrics, importances = train_model(n_samples=1000, seed=42)

    meta = get_model_metadata(metrics=metrics, importances=importances)

    print(f"   Model Version    : {meta['version']}")
    print(f"   Algorithm        : {meta['algorithm']}")
    print(f"   Target Metric    : {meta['target']}")

    print("\n2. Held-Out Evaluation Metrics:")
    print(f"   R² Score         : {metrics['r2']:.4f}")
    print(f"   Mean Abs Error   : {metrics['mae']:.4f}")
    print(f"   Root Mean Sq Err : {metrics['rmse']:.4f}")
    print(f"   Train Samples    : {metrics['train_samples']}")
    print(f"   Test Samples     : {metrics['test_samples']}")

    print("\n3. Feature Importances (FR-09 Risk Drivers):")
    for feat, imp in importances.items():
        bar = "█" * int(imp * 40)
        print(f"   - {feat:<15}: {imp:>6.2%} {bar}")

    print("\n4. Sample Inferences:")
    test_cases = [
        {"cve": "CVE-2024-21413 (Critical RCE)", "cvss": 9.8, "kev": 1, "age": 45},
        {"cve": "CVE-2023-38606 (High Privilege)", "cvss": 7.8, "kev": 1, "age": 365},
        {"cve": "CVE-2022-20095 (Medium Info)", "cvss": 5.3, "kev": 0, "age": 700},
        {"cve": "CVE-2021-00010 (Low Local)", "cvss": 2.1, "kev": 0, "age": 1200},
    ]

    for tc in test_cases:
        predicted = predict_lef(model, cvss_score=tc["cvss"], is_kev=tc["kev"], age_in_days=tc["age"])
        print(f"   * {tc['cve']:<32} (CVSS {tc['cvss']}, KEV={tc['kev']}) => Predicted LEF: {predicted:.2%}/yr")

    print(f"\n[Disclaimer]: {meta['disclaimer']}")
    print("=" * 65)


if __name__ == "__main__":
    main()
