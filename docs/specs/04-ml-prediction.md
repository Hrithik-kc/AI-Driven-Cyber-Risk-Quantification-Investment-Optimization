# Spec: 04-ml-prediction
Source: PRD v2.1 Section 4 (FR-08, FR-09) and Section 5.2 (AI/ML Component).

## Requirements
- **FR-08 (ML Prediction):** Expose a versioned prediction endpoint only for a defined target and valid model; show model version and limitations.
- **FR-09 (Risk Drivers):** Show the inputs contributing to the estimate through model feature importance or transparent rule contributions.
- **Section 5.2:**
  - Prediction Target: Annual Loss Event Frequency (LEF) ∈ [0.0, 1.0].
  - Algorithm: RandomForestRegressor baseline.
  - Features: CVSS v3 score (0.0–10.0), CISA KEV catalog presence (0 or 1), publication age in days (>= 0).
  - Held-out evaluation with R², MAE, RMSE metrics.
  - Transparent disclaimers stating predictions are decision-support estimates.

## Inputs / Outputs

### Single Prediction (`POST /api/ml/predict`)
- **Input:**
  - `cve_id` (optional string): e.g. "CVE-2024-21413"
  - `cvss_score` (float, 0.0–10.0): e.g. 9.8
  - `is_kev` (boolean): true if in CISA KEV
  - `age_in_days` (integer >= 0): e.g. 45
- **Output:**
  - `predicted_lef` (float in [0.0, 1.0])
  - `risk_level` ("Critical", "High", "Medium", "Low")
  - `risk_drivers` (CVSS percentage contribution, KEV threat boost, publication age)
  - `model_version`: "1.0.0-rf"
  - `disclaimer` (decision-support statement)

### Batch Prediction (`POST /api/ml/predict-batch`)
- **Input:** List of vulnerability objects.
- **Output:** List of predictions + aggregate portfolio summary (`count`, `mean_lef`, `max_lef`, severity counts).

### Model Info (`GET /api/ml/model-info`)
- Returns model specifications, training sample count, held-out evaluation metrics ($R^2$, MAE, RMSE), and feature importances.

## Implementation Files
- Engine: `backend/app/engine/ml_model.py`
- Service: `backend/app/services/ml_service.py`
- Router: `backend/app/api/routes/risk.py`
- Training script: `scripts/train_model.py`

## Acceptance Tests
- Unit tests: `backend/tests/unit/engine/test_ml_model.py`
- API tests: `backend/tests/api/test_ml_api.py`
