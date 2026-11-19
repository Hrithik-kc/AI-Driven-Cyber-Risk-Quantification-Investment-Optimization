# Spec: 03-monitoring (FR-21 & FR-23)

## Feature: Continuous Security Monitoring (FR-21)

### 1. Requirements
- **FR-21.1**: Scheduled and on-demand monitoring runs across configured security sources.
- **FR-21.2**: Data ingestion with normalization into platform schemas (`validate_security_record`).
- **FR-21.3**: Duplicate prevention using SHA-256 event fingerprinting (`generate_event_fingerprint`, `deduplicate_events`).
- **FR-21.4**: Execution telemetry tracking:
  - `run_id`, `started_at`, `completed_at`, `status`, `records_collected`, `records_processed`, `records_rejected`, `errors`.
- **FR-21.5**: Failure isolation: Failure in one security source does not interrupt or fail collection from healthy sources (`partial_failure` status).
- **FR-21.6**: Multi-criteria event filtering: query events by `source`, `severity`, `event_type`, `asset_id`, time window.
- **FR-21.7**: Provenance tracking (`data_label`, `source_id`, `imported_at`).

### 2. Monitoring Endpoints
- `POST /api/monitoring/runs`: Initiate automated or manual monitoring run across sources.
- `GET /api/monitoring/runs`: Query monitoring run execution history.
- `GET /api/monitoring/runs/{run_id}`: Inspect specific run details and source breakdown.
- `GET /api/monitoring/events`: List events with multi-criteria filtering (`source`, `severity`, `event_type`, `asset_id`).
- `GET /api/monitoring/events/{event_id}`: Retrieve single event details.
- `GET /api/monitoring/sources/health`: Overview of operational health across all sources.

---

## Feature: Continuous Risk Refresh (FR-23)

### 1. Requirements
- **FR-23.1**: Event-driven or manual recalculation of risk profiles upon significant security telemetry ingestion (`should_trigger_refresh`).
- **FR-23.2**: Reuse of pure Monte Carlo simulation engine (`math_engine.run_monte_carlo`) calculating:
  - Expected Annual Loss (EAL)
  - Value at Risk (VaR-95%)
  - Conditional Value at Risk (CVaR-95%)
- **FR-23.3**: Support for both Portfolio-level and Asset-level risk refresh scopes (`calculate_asset_risk_impact`).
- **FR-23.4**: Historical risk assessment preservation:
  - Previous assessments retained in `assessments` table.
  - Latest valid assessment designated with `is_latest = True`.
- **FR-23.5**: Failure resilience: Failed simulations record failure execution history without corrupting prior valid assessment records.
- **FR-23.6**: Duplicate suppression: Cooldown window prevents redundant simulations from identical rapid triggers.
- **FR-23.7**: Refresh execution tracking in `risk_refreshes` table (`refresh_id`, `trigger_reason`, `started_at`, `completed_at`, `previous_metrics`, `updated_metrics`).

### 2. Risk Refresh Endpoints
- `POST /api/risk/refresh`: Trigger risk refresh (portfolio or asset scope, with reason).
- `POST /api/risk/refresh/portfolio`: Portfolio-wide refresh shortcut.
- `POST /api/risk/refresh/asset/{asset_id}`: Asset-targeted refresh.
- `GET /api/risk/refresh/status`: System refresh status, cooldown state, and last refresh.
- `GET /api/risk/refresh/history`: Audit log of risk refresh runs.
- `GET /api/risk/refresh/trends`: Historical risk trajectory (EAL, VaR, CVaR over time).
- `GET /api/risk/assessments/latest`: Current validated risk metrics.

### 3. Acceptance Tests & Evidence
- **FR-21 Engine Tests**: `backend/tests/unit/engine/test_monitoring.py`, `backend/tests/unit/engine/test_monitoring_engine_ext.py` (5/5 passed).
- **FR-21 Service Tests**: `backend/tests/unit/services/test_monitoring_service_ext.py` (4/4 passed).
- **FR-21 API Tests**: `backend/tests/api/test_monitoring_api.py`, `backend/tests/api/test_continuous_monitoring_api.py` (4/4 passed).
- **FR-23 Engine Tests**: `backend/tests/unit/engine/test_risk_refresh_engine.py` (7/7 passed).
- **FR-23 Service Tests**: `backend/tests/unit/services/test_risk_refresh_service.py` (5/5 passed).
- **FR-23 API Tests**: `backend/tests/api/test_risk_refresh_api.py` (7/7 passed).
- **E2E Integration Test**: `backend/tests/e2e/test_fr21_fr22_fr23_pipeline.py` (passed).
