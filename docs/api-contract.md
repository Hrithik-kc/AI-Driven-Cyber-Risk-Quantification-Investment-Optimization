# API Contract (from PRD Section 7.1)

## Data Ingestion & Provenance (FR-02, FR-03, FR-04)

### `POST /api/data/upload` & `POST /data/upload`
Uploads and validates a CSV dataset with provenance tracking and deduplication.
- **Content-Type:** `multipart/form-data`
- **Parameters:**
  - `file`: CSV file (required, max 10MB)
  - `dataset_type`: `assets` | `vulnerabilities` | `incident_assumptions` (required)
  - `source_name`: string (required, e.g. "AssetManager", "Tenable Scanner")
  - `source_type`: string (required, e.g. "asset_inventory", "vulnerability_scanner")
  - `data_label`: `observed` | `user_provided` | `synthetic` | `predicted` (required, no default)
  - `allow_partial`: boolean (default `false`)
- **Response:**
  ```json
  {
    "dataset_id": 1,
    "dataset_type": "assets",
    "status": "accepted",
    "rows_received": 20,
    "rows_accepted": 20,
    "rows_rejected": 0,
    "total_errors": 0,
    "total_warnings": 0,
    "errors": [],
    "warnings": [],
    "source_metadata": {
      "source_name": "AssetManager",
      "source_type": "asset_inventory",
      "imported_at": "2026-11-03T10:00:00Z",
      "dataset_hash": "...",
      "dataset_version": 1,
      "data_label": "synthetic"
    }
  }
  ```

### `GET /api/data/datasets` & `GET /data/datasets`
Lists all imported dataset audit records and provenance metadata.

### `GET /api/data/datasets/{id}` & `GET /data/datasets/{id}`
Returns detailed provenance, raw file storage path, and validation statistics for a single dataset.

---

## Risk Assessment & Optimization (FR-07, FR-10, FR-11, FR-14, FR-15)
- `POST /api/assess`: Quantitative Monte Carlo loss simulation (EAL, VaR-95%, CVaR-95%).
- `POST /api/optimize`: Budget-constrained 0/1 integer linear programming control optimization.
- `GET /api/dashboard`: Historical assessment runs for charting.

## Stress Testing Suite (FR-27)
- `POST /api/stress-tests/run` (and aliases `POST /api/scenarios/simulate`, `POST /scenarios/simulate`):
  Evaluates adverse cyber risk conditions across 5 standard scenarios (Increased Threat Frequency [2x], Reduced Control Effectiveness [50%], Increased Loss Severity [1.5x], Combined Stress, and Control Failure) or custom parameterizations.
  - **Request:**
    ```json
    {
      "assessment_id": 1,
      "lef": 0.35,
      "lm_mean": 50000.0,
      "lm_std": 1.0,
      "controls": [{"id": 1, "name": "WAF", "effectiveness": 0.30}],
      "scenarios": [
        {"scenario_type": "increased_threat_frequency", "frequency_multiplier": 2.0}
      ],
      "iterations": 10000,
      "seed": 42
    }
    ```
  - **Response:**
    ```json
    {
      "baseline_metrics": {"eal": 15000.0, "var_95": 60000.0, "cvar_95": 85000.0},
      "scenarios": [
        {
          "scenario_type": "increased_threat_frequency",
          "name": "Increased Threat Frequency",
          "description": "...",
          "applied_parameters": {"frequency_multiplier": 2.0},
          "stressed_metrics": {"eal": 30000.0, "var_95": 115000.0, "cvar_95": 160000.0},
          "absolute_changes": {"delta_eal": 15000.0, "delta_var_95": 55000.0, "delta_cvar_95": 75000.0},
          "percentage_changes": {"pct_change_eal": 100.0, "pct_change_var_95": 91.67, "pct_change_cvar_95": 88.24},
          "warnings": []
        }
      ],
      "summary": {
        "baseline_eal": 15000.0,
        "worst_case_scenario": {"scenario_type": "increased_threat_frequency", "delta_eal": 15000.0},
        "max_eal_increase": 15000.0,
        "total_scenarios_evaluated": 1
      },
      "warnings": []
    }
    ```

## ML & Explainability (FR-08, FR-09)
- `POST /api/ml/predict`: Single vulnerability Loss Event Frequency (LEF) inference.
- `POST /api/ml/predict-batch`: Batch vulnerability risk prediction.
- `GET /api/ml/model-info`: RandomForest training metadata and held-out evaluation metrics ($R^2$, MAE, RMSE).

## Reports & Exports (FR-18)
- `POST /api/reports/export/csv`: Tabular export of assessment and remediation portfolios.
- `POST /api/reports/export/pdf`: Formatted executive PDF report download.
- `GET /api/reports/export/assessment/{id}/csv`: Historical assessment CSV export.
- `GET /api/reports/export/assessment/{id}/pdf`: Historical assessment PDF export.
