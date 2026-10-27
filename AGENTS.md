# AGENTS.md - Cyber Risk Quantification Platform

Decision-support prototype that turns cybersecurity data into financial risk
estimates (EAL, VaR/CVaR) and recommends budget-constrained control investments.
Source of truth: `docs/PRD_v2.1.docx` (split into `docs/specs/`).

## Stack
- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, SQLite, pandas, NumPy, SciPy, PuLP, scikit-learn
- Frontend: Next.js (App Router), TypeScript, Tailwind CSS, Recharts
- Tests: pytest (backend), existing frontend test tooling

## Layout (read before editing)
- `backend/app/engine/`    PURE calculation logic. No FastAPI/SQLAlchemy imports.
- `backend/app/services/`  Orchestration (DB + engine + adapters).
- `backend/app/api/routes/` Thin HTTP layer only.
- `backend/app/ingestion/` CSV schemas and validation.
- `backend/app/adapters/`  Security-source adapters (SIEM/IAM/EDR/CSPM/asset/threat intel).
- `frontend/src/app/(dashboard)/` One folder per page.
- `docs/specs/`            One spec per module. Work from these, not the whole PRD.

## Workflow
1. Read the relevant file in `docs/specs/` and the rules in `.agents/rules/`.
2. Write the test first (hand-calculated values for anything in `engine/`).
3. Implement the smallest change that passes.
4. Run `make test`. Update `docs/traceability-matrix.md`.

## Never
- Fake a successful refresh, or show simulated data as live.
- Present synthetic data as observed, or claim validated loss prediction or compliance.
- Put secrets in code or CSVs. Auto-apply security controls.
- Make destructive database migrations.
