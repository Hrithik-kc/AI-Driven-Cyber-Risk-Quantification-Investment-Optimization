# Traceability matrix
| FR-ID | Feature | Status (implemented/partial/missing/broken) | Code | Test evidence |
|-------|---------|---------------------------------------------|------|---------------|
| FR-01 | Overview dashboard | partial | backend/app/main.py (`GET /api/dashboard`) | manual API verification |
| FR-02 | CSV data upload | missing | backend/app/ingestion/ | |
| FR-03 | Data source tracking | missing | | |
| FR-04 | Data cleaning | missing | | |
| FR-05 | Vulnerability view | missing | | |
| FR-06 | Asset management | missing | | |
| FR-07 | Risk assessment | implemented | backend/app/main.py (`POST /api/assess`), backend/app/engine/math_engine.py | manual API verification |
| FR-08 | ML prediction | implemented | backend/app/engine/ml_model.py, backend/app/services/ml_service.py, backend/app/api/routes/risk.py | backend/tests/unit/engine/test_ml_model.py, backend/tests/api/test_ml_api.py |
| FR-09 | Risk drivers | implemented | backend/app/engine/ml_model.py, backend/app/services/ml_service.py | backend/tests/unit/engine/test_ml_model.py |
| FR-10 | Expected Annual Loss | implemented | backend/app/engine/math_engine.py (`run_monte_carlo`) | backend/app/main.py |
| FR-11 | VaR/CVaR | implemented | backend/app/engine/math_engine.py (`run_monte_carlo`) | backend/app/main.py |
| FR-12 | Scenario builder | partial | backend/app/engine/math_engine.py, backend/app/services/optimization_service.py | backend/tests/unit/engine/test_optimizer.py |
| FR-13 | Control library | implemented | backend/app/models.py, backend/app/main.py (`_seed_controls_if_empty`) | DB initialization |
| FR-14 | Investment optimizer | implemented | backend/app/engine/optimizer/, backend/app/engine/math_engine.py, backend/app/services/optimization_service.py, backend/app/api/routes/investments.py | backend/tests/unit/engine/test_optimizer.py |
| FR-15 | ROI / ROSI | implemented | backend/app/engine/math_engine.py (`optimize_investments`) | backend/tests/unit/engine/test_optimizer.py |
| FR-16 | Comparison | implemented | backend/app/engine/optimizer/solve.py | backend/tests/unit/engine/test_optimizer.py |
| FR-17 | Assessment history | implemented | backend/app/models.py, backend/app/main.py (`GET /api/dashboard`) | DB persistence |
| FR-18 | Export | implemented | backend/app/services/report_service.py, backend/app/api/routes/reports.py | backend/tests/unit/services/test_report_service.py, backend/tests/api/test_report_api.py |
| FR-19 | Error handling | implemented | backend/app/main.py, backend/app/engine/optimizer/constraints.py | input validation / infeasibility handlers |
| FR-20 | Methodology page | missing | docs/specs/, docs/methodology/ | |
