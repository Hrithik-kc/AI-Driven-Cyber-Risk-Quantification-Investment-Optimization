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

## ML & Explainability (FR-08, FR-09)
- `POST /api/ml/predict`: Single vulnerability Loss Event Frequency (LEF) inference.
- `POST /api/ml/predict-batch`: Batch vulnerability risk prediction.
- `GET /api/ml/model-info`: RandomForest training metadata and held-out evaluation metrics ($R^2$, MAE, RMSE).

## Reports & Exports (FR-18)
- `POST /api/reports/export/csv`: Tabular export of assessment and remediation portfolios.
- `POST /api/reports/export/pdf`: Formatted executive PDF report download.
- `GET /api/reports/export/assessment/{id}/csv`: Historical assessment CSV export.
- `GET /api/reports/export/assessment/{id}/pdf`: Historical assessment PDF export.
