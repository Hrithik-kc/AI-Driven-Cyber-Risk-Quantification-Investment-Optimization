# Traceability matrix
| FR-ID | Feature | Status (implemented/partial/missing/broken) | Code | Test evidence |
|-------|---------|---------------------------------------------|------|---------------|
| FR-01 | Overview dashboard | partial | backend/app/main.py (`GET /api/dashboard`) | manual API verification |
| FR-02 | CSV data upload | implemented | backend/app/api/routes/data_upload.py, backend/app/services/ingestion_service.py | backend/tests/api/test_data_upload.py |
| FR-03 | Data validation and cleaning | implemented | backend/app/ingestion/validators.py, normalizer.py, schemas/ | backend/tests/unit/ingestion/ (24/24 passed), backend/tests/api/test_data_upload.py |
| FR-04 | Data provenance | implemented | backend/app/models.py (`Dataset`), backend/app/services/ingestion_service.py | backend/tests/api/test_data_upload.py |
| FR-05 | Vulnerability view | partial | backend/app/models.py (`VulnerabilityRecord`), backend/app/ingestion/schemas/vulnerabilities.py | backend/tests/api/test_data_upload.py |
| FR-06 | Asset management | partial | backend/app/models.py (`AssetRecord`), backend/app/ingestion/schemas/assets.py | backend/tests/api/test_data_upload.py |
| FR-07 | Risk assessment | implemented | backend/app/main.py (`POST /api/assess`), backend/app/engine/simulation.py | backend/tests/unit/engine/test_simulation.py |
| FR-08 | ML prediction | implemented | backend/app/engine/ml_model.py, backend/app/services/ml_service.py, backend/app/api/routes/risk.py | backend/tests/unit/engine/test_ml_model.py, backend/tests/api/test_ml_api.py |
| FR-09 | Risk drivers | implemented | backend/app/engine/ml_model.py, backend/app/services/ml_service.py | backend/tests/unit/engine/test_ml_model.py |
| FR-10 | Expected Annual Loss | implemented | backend/app/engine/eal.py, backend/app/engine/simulation.py | backend/tests/unit/engine/test_eal.py, backend/tests/unit/engine/test_simulation.py |
| FR-11 | VaR/CVaR | implemented | backend/app/engine/simulation.py (`run_monte_carlo`) | backend/tests/unit/engine/test_simulation.py |
| FR-12 | Scenario builder | partial | backend/app/engine/math_engine.py, backend/app/services/optimization_service.py | backend/tests/unit/engine/test_optimizer.py |
| FR-13 | Control library | implemented | backend/app/models.py, backend/app/main.py (`_seed_controls_if_empty`) | DB initialization |
| FR-14 | Investment optimizer | implemented | backend/app/engine/optimizer/, backend/app/engine/math_engine.py, backend/app/services/optimization_service.py, backend/app/api/routes/investments.py | backend/tests/unit/engine/test_optimizer.py (8/8 passed) |
| FR-15 | ROI / ROSI | implemented | backend/app/engine/math_engine.py (`optimize_investments`) | backend/tests/unit/engine/test_optimizer.py (8/8 passed) |
| FR-16 | Comparison | implemented | backend/app/engine/optimizer/solve.py | backend/tests/unit/engine/test_optimizer.py (8/8 passed) |
| FR-17 | Assessment history | implemented | backend/app/models.py, backend/app/main.py (`GET /api/dashboard`) | DB persistence |
| FR-18 | Export | implemented | backend/app/services/report_service.py, backend/app/api/routes/reports.py | backend/tests/unit/services/test_report_service.py, backend/tests/api/test_report_api.py |
| FR-19 | Error handling | implemented | backend/app/ingestion/validators.py, backend/app/main.py, backend/app/engine/optimizer/constraints.py | backend/tests/api/test_data_upload.py, backend/tests/unit/ingestion/ |
| FR-20 | Methodology page | missing | docs/specs/, docs/methodology/ | |
| FR-25 | Business-service and downtime analysis | implemented | backend/app/engine/business_impact.py, backend/app/services/business_impact_service.py, backend/app/api/routes/business_impact.py, backend/app/models.py (`BusinessServiceRecord`, `DowntimeAssumptionRecord`) | backend/tests/unit/engine/test_business_impact.py (9/9 passed), backend/tests/unit/services/test_business_impact_service.py (3/3 passed), backend/tests/api/test_business_impact_api.py (6/6 passed) |
| FR-27 | Stress testing suite | implemented | backend/app/engine/stress.py, backend/app/services/stress_testing_service.py, backend/app/api/routes/stress_tests.py, backend/app/schemas/stress.py | backend/tests/unit/engine/test_stress.py (15/15 passed), backend/tests/unit/services/test_stress_testing_service.py (7/7 passed), backend/tests/api/test_stress_api.py (11/11 passed) |
| FR-28 | Remediation recommendations | implemented | backend/app/engine/prioritization.py, backend/app/services/recommendation_service.py, backend/app/api/routes/recommendations.py, backend/app/models.py (`RecommendationRecord`) | backend/tests/unit/engine/test_prioritization.py (5/5 passed), backend/tests/unit/services/test_recommendation_service.py (2/2 passed), backend/tests/api/test_recommendations_api.py (5/5 passed) |
| FR-31 | Governance and compliance mapping | implemented | backend/app/engine/governance/, backend/app/services/governance_service.py, backend/app/api/routes/framework.py, backend/app/models.py (`FrameworkMappingRecord`), data/reference/nist_csf_2_0.json | backend/tests/unit/engine/test_governance.py (5/5 passed), backend/tests/unit/services/test_governance_service.py (3/3 passed), backend/tests/api/test_framework_api.py (7/7 passed) |
