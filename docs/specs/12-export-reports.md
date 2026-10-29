# Spec: 12-export-reports
Source: PRD v2.1 Section 4 (FR-18: Export) and Section 6.4 (Reporting & Governance).

## Requirements
- **FR-18 (Export):** Export full quantitative risk analysis and optimization recommendations to CSV and PDF formats after analysis.
- **Data Honesty & Compliance:**
  - Reports must clearly display data provenance labels (`user_assumption`, `synthetic`, `simulated`, `predicted`).
  - Reports must never claim compliance certification or guaranteed incident prevention.
  - Reports must include the mandatory disclaimer:
    `"Notice: Outputs are decision-support estimates requiring qualified human review. Not a compliance certification or validated loss prediction."`
- **Output Formats:**
  - **CSV (`text/csv`):** Tabular download of risk assessment metrics (EAL, VaR-95, CVaR-95) and optimization portfolio allocations (selected controls, individual costs, reductions, rationales).
  - **PDF (`application/pdf`):** Formatted executive report with title, generation timestamp, executive KPI summary table, recommended investment portfolio breakdown, and disclaimer footer.

## API Endpoints
- `POST /api/reports/export/csv`: Accepts assessment and/or optimization payload; returns downloadable CSV attachment.
- `POST /api/reports/export/pdf`: Accepts assessment and/or optimization payload; returns downloadable PDF attachment.
- `GET /api/reports/export/assessment/{id}/csv`: Exports specific historical assessment from database to CSV.
- `GET /api/reports/export/assessment/{id}/pdf`: Exports specific historical assessment from database to PDF.

## Implementation Files
- Service: `backend/app/services/report_service.py`
- Router: `backend/app/api/routes/reports.py`
- Tests: `backend/tests/unit/services/test_report_service.py`, `backend/tests/api/test_report_api.py`

