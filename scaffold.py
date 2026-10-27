#!/usr/bin/env python3
"""
Scaffold for: AI-Driven Cyber Risk Quantification & Investment Optimization (PRD v2.1)

Usage (from inside your empty project folder):
    python scaffold.py

Safe to re-run: it NEVER overwrites a file that already exists.
Works on Windows, macOS and Linux (needs only Python 3.8+).
"""
from pathlib import Path

ROOT = Path.cwd()

# --------------------------------------------------------------------------
# 1. Folders (a .gitkeep is added to any folder that ends up empty)
# --------------------------------------------------------------------------
DIRS = [
    ".agents/rules", ".agents/workflows",
    ".agents/skills/risk-formulas", ".agents/skills/csv-ingestion",
    ".agents/skills/optimizer-constraints", ".agents/skills/governance-mapping",
    ".agents/skills/dashboard-components",
    "docs/specs", "docs/methodology", "docs/decisions",
    "data/sample/changed", "data/reference", "data/raw_uploads", "data/snapshots", "data/models",
    "scripts",
    # backend
    "backend/alembic/versions",
    "backend/app/core", "backend/app/api/routes", "backend/app/schemas",
    "backend/app/db/models", "backend/app/services",
    "backend/app/ingestion/schemas", "backend/app/adapters",
    "backend/app/engine/optimizer", "backend/app/engine/governance",
    "backend/app/engine/ml/experiments",
    "backend/tests/fixtures", "backend/tests/unit/engine",
    "backend/tests/unit/ingestion", "backend/tests/api", "backend/tests/e2e",
    # frontend (create-next-app creates src/app itself; these are our additions)
    "frontend/src/app/(dashboard)/overview", "frontend/src/app/(dashboard)/assets",
    "frontend/src/app/(dashboard)/vulnerabilities", "frontend/src/app/(dashboard)/risk-analysis",
    "frontend/src/app/(dashboard)/scenarios", "frontend/src/app/(dashboard)/investments",
    "frontend/src/app/(dashboard)/data-sources", "frontend/src/app/(dashboard)/governance",
    "frontend/src/app/(dashboard)/history", "frontend/src/app/(dashboard)/reports",
    "frontend/src/app/(dashboard)/methodology",
    "frontend/src/components/ui", "frontend/src/components/layout",
    "frontend/src/components/charts", "frontend/src/components/tables",
    "frontend/src/components/status",
    "frontend/src/components/features/executive-view",
    "frontend/src/components/features/technical-view",
    "frontend/src/components/features/upload",
    "frontend/src/components/features/optimizer",
    "frontend/src/lib/api", "frontend/src/lib/types", "frontend/src/hooks",
    "frontend/tests",
]

# --------------------------------------------------------------------------
# 2. Empty placeholder files (Python files get a one-line docstring)
# --------------------------------------------------------------------------
PY_STUBS = {
    "backend/app/main.py": "FastAPI entry point.",
    "backend/app/core/config.py": "Settings loaded from environment variables.",
    "backend/app/core/errors.py": "Custom exceptions and consistent error responses.",
    "backend/app/core/logging.py": "Logging setup.",
    "backend/app/core/constants.py": "Shared constants (data labels, source statuses).",
    "backend/app/api/deps.py": "Shared FastAPI dependencies.",
    "backend/app/db/session.py": "Database engine and session.",
    "backend/app/db/base.py": "SQLAlchemy declarative base.",
    "backend/app/ingestion/validators.py": "Generic CSV validation helpers.",
    "backend/app/ingestion/normalizer.py": "Normalize validated rows to the internal model.",
    "backend/app/ingestion/dedup.py": "Duplicate detection via stable keys and hashes.",
    "backend/app/adapters/base.py": "SourceAdapter interface and SourceStatus enum.",
    "backend/app/adapters/registry.py": "Adapter registry.",
    "backend/app/adapters/csv_adapter.py": "Generic CSV adapter.",
    "backend/app/adapters/siem_sample.py": "Sample SIEM adapter (simulated).",
    "backend/app/adapters/iam_sample.py": "Sample IAM adapter (simulated).",
    "backend/app/adapters/edr_sample.py": "Sample EDR adapter (simulated).",
    "backend/app/adapters/cspm_sample.py": "Sample CSPM adapter (simulated).",
    "backend/app/adapters/asset_inventory.py": "Asset inventory adapter.",
    "backend/app/adapters/threat_intel_nvd_kev.py": "NVD / CISA KEV threat-intel adapter.",
    "backend/app/engine/units.py": "Currency, time and annualization helpers. PURE: no web/DB imports.",
    "backend/app/engine/eal.py": "Expected Annual Loss = LEF x LM.",
    "backend/app/engine/simulation.py": "Frequency-severity simulation, VaR, CVaR (seeded).",
    "backend/app/engine/business_impact.py": "Downtime and business impact, no double counting.",
    "backend/app/engine/control_effects.py": "Control -> scenario -> frequency/severity effect.",
    "backend/app/engine/stress.py": "Stress-test calculations.",
    "backend/app/engine/roi.py": "ROI and ROSI with zero-cost handling.",
    "backend/app/engine/prioritization.py": "Rule-based risk scoring and drivers.",
    "backend/app/engine/optimizer/model.py": "Optimization model definition (PuLP).",
    "backend/app/engine/optimizer/constraints.py": "Budget, required, excluded, dependency constraints.",
    "backend/app/engine/optimizer/solve.py": "Solve and report feasibility.",
    "backend/app/engine/governance/mapper.py": "Control -> framework mapping.",
    "backend/app/engine/governance/gap_analysis.py": "Mapped / unmapped / evidence-missing gaps.",
    "backend/app/engine/ml/target.py": "Prediction target definition.",
    "backend/app/engine/ml/features.py": "Feature preparation.",
    "backend/app/engine/ml/train.py": "Model training.",
    "backend/app/engine/ml/evaluate.py": "Held-out evaluation.",
    "backend/app/engine/ml/predict.py": "Inference.",
    "backend/app/engine/ml/rule_fallback.py": "Labeled rule-based fallback.",
    "backend/tests/conftest.py": "Shared pytest fixtures.",
    "scripts/seed_db.py": "Load sample data into the database.",
    "scripts/generate_sample_data.py": "Generate synthetic sample CSVs.",
    "scripts/train_model.py": "Train and save the ML model.",
}

# route files and service files follow a naming pattern
for r in ["health", "data_upload", "sources", "assets", "vulnerabilities", "risk",
          "scenarios", "investments", "assessments", "recommendations", "framework", "reports"]:
    PY_STUBS[f"backend/app/api/routes/{r}.py"] = f"Routes for {r}. Keep thin: parse -> service -> return."
for s in ["ingestion", "provenance", "monitoring", "assessment", "scenario",
          "optimization", "recommendation", "governance", "report"]:
    PY_STUBS[f"backend/app/services/{s}_service.py"] = f"{s} service: orchestrates DB + engine."
for m in ["asset", "vulnerability", "control", "service", "source_event", "assessment",
          "scenario", "framework_mapping", "recommendation", "dataset_version"]:
    PY_STUBS[f"backend/app/db/models/{m}.py"] = f"ORM model: {m}."
for c in ["assets", "vulnerabilities", "incident_assumptions", "controls", "scenario_controls",
          "business_services", "downtime_assumptions", "source_events", "framework_mappings"]:
    PY_STUBS[f"backend/app/ingestion/schemas/{c}.py"] = f"CSV schema for {c}.csv."
for t in ["test_eal", "test_simulation", "test_business_impact", "test_control_effects",
          "test_stress", "test_roi", "test_optimizer", "test_governance"]:
    PY_STUBS[f"backend/tests/unit/engine/{t}.py"] = "Hand-calculated test cases."
PY_STUBS["backend/tests/e2e/test_full_workflow.py"] = "import -> assess -> scenario -> optimize -> compare -> report."

# every package folder needs __init__.py
PACKAGES = ["backend/app", "backend/app/core", "backend/app/api", "backend/app/api/routes",
            "backend/app/schemas", "backend/app/db", "backend/app/db/models",
            "backend/app/services", "backend/app/ingestion", "backend/app/ingestion/schemas",
            "backend/app/adapters", "backend/app/engine", "backend/app/engine/optimizer",
            "backend/app/engine/governance", "backend/app/engine/ml",
            "backend/app/engine/ml/experiments", "backend/tests"]

SPEC_NAMES = [
    "01-ingestion", "02-source-adapters", "03-monitoring", "04-ml-prediction",
    "05-risk-quantification", "06-business-impact", "07-controls-maturity",
    "08-scenarios-stress", "09-optimizer-remediation", "10-roi-rosi", "11-governance-mapping",
]
SAMPLE_CSVS = ["assets", "vulnerabilities", "incident_assumptions", "controls",
               "scenario_controls", "business_services", "downtime_assumptions",
               "source_events", "framework_mappings"]

# --------------------------------------------------------------------------
# 3. Files with real starter content
# --------------------------------------------------------------------------
FILES = {}

FILES["AGENTS.md"] = """# AGENTS.md - Cyber Risk Quantification Platform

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
"""

FILES["GEMINI.md"] = "# GEMINI.md\n\nFollow all instructions in `AGENTS.md` and `.agents/rules/`.\n"

FILES[".agents/rules/00-project-context.md"] = """# Project context
- This is an ACADEMIC PROTOTYPE. All financial outputs are estimates; default currency is INR.
- Priority terms: Must = required, Should = if feasible, Future = deferred.
- Build vertical slices: upload -> validate -> assess -> scenario -> optimize -> export.
- Defer ML, scheduled refresh, live connectors and PDF export until the core works.
- Do not add a new framework or database without a demonstrated need.
"""

FILES[".agents/rules/10-architecture-boundaries.md"] = """# Architecture boundaries
Dependency direction: api -> services -> (engine, adapters, ingestion, db).
- `engine/` must NOT import fastapi, sqlalchemy, or anything from api/services/db.
- Route handlers contain no business logic: parse, call a service, return.
- All source joins use explicit IDs or documented matching rules. Never silently infer a match.
- Same seed + same data + same config = same result (reproducibility).
"""

FILES[".agents/rules/20-data-honesty-labels.md"] = """# Data honesty
Every record and result carries one label: observed | imported | user_assumption | synthetic | predicted.
Connector status is one of: live, imported, simulated, unavailable, error.
- Never show simulated records as live telemetry.
- A failed refresh must report failure and must not overwrite the last valid assessment.
- CVSS is not incident probability. A KEV match does not mean the org is compromised.
- Show a disclaimer: outputs are estimates requiring qualified review.
- No compliance-certification claims. Mappings use mapped / unmapped / evidence-missing / review-required.
"""

FILES[".agents/rules/30-testing-standards.md"] = """# Testing standards
- Every function in `engine/` needs unit tests with hand-calculated expected values.
- Test edge cases: zero frequency, zero loss, zero cost, invalid probability, unit mismatch, extreme loss.
- Optimizer tests: zero, small, normal and infeasible budgets. Spend must never exceed budget.
- Ingestion tests: valid, malformed, empty, missing-column, duplicate, oversized, invalid-value files.
- Use fixed seeds for simulations. Keep fixtures tiny in `backend/tests/fixtures/`.
"""

FILES[".agents/rules/40-security-uploads.md"] = """# Security and uploads
- Accept CSV only. Reject executables and unsupported types. Enforce a size limit.
- Never ingest passwords, private keys or credentials. Reject columns that look like secrets.
- Use parameterized queries via SQLAlchemy. Secrets live in `.env` only, never committed.
- Use synthetic or anonymized demo data. Never write to production security settings.
"""

FILES[".agents/rules/50-frontend-conventions.md"] = """# Frontend conventions
- One folder per page under `src/app/(dashboard)/`. Shared pieces go in `src/components/`.
- Every chart has a title, axis labels, units and a one-line metric explanation.
- Show a DataLabelBadge wherever data origin matters, and a FreshnessIndicator for sources.
- Handle loading, empty, success, warning, stale and error states on every data view.
- No hardcoded dashboard numbers. Everything comes from the API.
- Keyboard operable, semantic headings, accessible labels, readable contrast, responsive.
"""

FILES[".agents/workflows/new-endpoint.md"] = """# /new-endpoint
1. Read `docs/api-contract.md` and the matching spec in `docs/specs/`.
2. Add Pydantic schemas in `backend/app/schemas/`.
3. Put logic in a service (and `engine/` if it is calculation). Keep the route thin.
4. Add an API test in `backend/tests/api/`.
5. Add the client function in `frontend/src/lib/api/` and a type in `frontend/src/lib/types/`.
6. Update `docs/traceability-matrix.md`.
"""

FILES[".agents/workflows/new-csv-schema.md"] = """# /new-csv-schema
1. Define the schema in `backend/app/ingestion/schemas/<name>.py` (columns, types, ranges, keys).
2. Add a valid sample in `data/sample/` and tiny bad fixtures in `backend/tests/fixtures/`.
3. Add ingestion tests for valid, missing-column, duplicate and invalid-value cases.
4. Return row-level, actionable error messages.
"""

FILES[".agents/workflows/new-adapter.md"] = """# /new-adapter
1. Implement the `SourceAdapter` interface from `backend/app/adapters/base.py`.
2. It must use the SAME validation and normalization pipeline as every other source.
3. Set an honest status (live / imported / simulated / unavailable / error).
4. Record last_attempt, last_success and freshness. Add tests, including a failure case.
"""

FILES[".agents/workflows/milestone-check.md"] = """# /milestone-check
1. List the FR-IDs in the current milestone (see PRD section 14).
2. For each, find the code and tests. Mark implemented / partial / missing / broken.
3. Update `docs/traceability-matrix.md` with evidence (file + passing test). No evidence = not done.
"""

FILES[".agents/workflows/e2e-demo.md"] = """# /e2e-demo
Run import -> assess -> scenario/stress -> optimize -> compare -> export using `data/sample/`.
Fix anything that needs source-code edits to complete. Run `scripts/run_e2e_demo.sh`.
"""

FILES[".agents/skills/risk-formulas/SKILL.md"] = """---
name: risk-formulas
description: Use when implementing or testing EAL, VaR, CVaR, downtime loss, ROI or ROSI in backend/app/engine.
---
# Risk formulas
- EAL = LEF (events per year) x LM (loss per event). Money per year. Keep units consistent.
- VaR(alpha) = alpha-quantile of simulated annual loss. CVaR = mean of losses >= VaR.
- Simulation: Poisson frequency x severity distribution; always take a seed; report count, alpha, horizon.
- Downtime loss = outage_hours x cost_per_hour, only if not already inside loss magnitude.
- ROI = (annual loss reduction - annualized cost) / annualized cost x 100. Zero cost: return undefined + explain.
- Controls reduce frequency, severity, or both, ONLY on their mapped scenarios.
- Maturity is NOT effectiveness. Keep separate fields.
"""

FILES[".agents/skills/csv-ingestion/SKILL.md"] = """---
name: csv-ingestion
description: Use when adding or changing CSV import, validation, provenance or deduplication.
---
# CSV ingestion
Validate schema, types, ranges, required fields, duplicate keys, units, unknown references.
Keep the raw upload in `data/raw_uploads/`; store normalized records separately.
Record source name/type, import time, dataset hash/version and a data label per dataset.
Return row-level errors a non-developer can act on.
"""

FILES[".agents/skills/optimizer-constraints/SKILL.md"] = """---
name: optimizer-constraints
description: Use when working on the budget-constrained control optimizer.
---
# Optimizer
Binary variable per control. Constraint: total cost <= budget, plus required, excluded and dependency rules.
Objective: minimize modeled residual risk (or maximize loss reduction). Model overlaps or disclose the simplification.
If infeasible, return status + reason. Never silently relax constraints.
"""

FILES[".agents/skills/governance-mapping/SKILL.md"] = """---
name: governance-mapping
description: Use when mapping controls and evidence to NIST CSF 2.0 or reporting framework gaps.
---
# Governance mapping
Reference data: `data/reference/nist_csf_2_0.json`.
States: mapped, unmapped, evidence-missing, review-required. Store rationale and reviewer status.
Link gaps to high-risk assets and remediation where data supports it. Never claim compliance.
"""

FILES[".agents/skills/dashboard-components/SKILL.md"] = """---
name: dashboard-components
description: Use when building executive or technical dashboard UI, charts and tables.
---
# Dashboard components
Executive view: top exposures, baseline vs residual risk, VaR/CVaR with confidence, budget/spend, ROI/ROSI, changes, gaps.
Technical view: filterable tables, risk drivers, source freshness, control maturity, scenario assumptions.
Reuse components in `src/components/`. Charts need title, units, labels, short explanation.
"""

FILES["docs/traceability-matrix.md"] = """# Traceability matrix
| FR-ID | Feature | Status (implemented/partial/missing/broken) | Code | Test evidence |
|-------|---------|---------------------------------------------|------|---------------|
| FR-01 | Overview dashboard | missing | | |
| FR-02 | CSV data upload | missing | | |
| FR-10 | Expected Annual Loss | missing | | |
| FR-11 | VaR/CVaR | missing | | |
| FR-14 | Investment optimizer | missing | | |

(Add FR-03 ... FR-36 from PRD section 4.)
"""

FILES["docs/api-contract.md"] = """# API contract (from PRD section 7.1)
GET /health | POST /data/upload | POST /sources/{source_type}/refresh | GET /sources/status
GET /assets | GET /vulnerabilities | POST /risk/assess | POST /scenarios/simulate
POST /investments/optimize | GET /assessments/{id} | GET /recommendations
GET /framework/mappings | GET /reports/{id}
"""

FILES["docs/PRD_PLACE_HERE.txt"] = "Copy PRD_version_2_1.docx into this folder and rename it PRD_v2.1.docx.\nThen delete this file.\n"

FILES["data/reference/maturity_scale.yaml"] = """# Maturity scale (define what each level means; it is NOT effectiveness)
levels:
  0: {name: Not implemented, meaning: "No control in place"}
  1: {name: Initial, meaning: "Ad hoc, undocumented"}
  2: {name: Developing, meaning: "Documented but inconsistent"}
  3: {name: Defined, meaning: "Standardized and mostly followed"}
  4: {name: Managed, meaning: "Measured and reviewed"}
  5: {name: Optimized, meaning: "Continuously improved"}
"""

FILES["data/reference/default_assumptions.yaml"] = """# Defaults used when the user does not supply values. Always label as assumptions.
currency: INR
simulation: {runs: 10000, confidence_level: 0.95, horizon_years: 1, seed: 42}
freshness_threshold_hours: 168
"""

FILES["scripts/run_e2e_demo.sh"] = """#!/usr/bin/env bash
set -e
python scripts/seed_db.py
cd backend && pytest tests/e2e -q
"""

FILES[".env.example"] = """DATABASE_URL=sqlite:///./data/app.db
MAX_UPLOAD_MB=10
SIMULATION_SEED=42
# Never commit real secrets. Copy this file to .env.
"""

FILES[".gitignore"] = """.env
__pycache__/
*.pyc
.venv/
node_modules/
.next/
data/app.db
data/raw_uploads/*
data/snapshots/*
data/models/*
!data/raw_uploads/.gitkeep
!data/snapshots/.gitkeep
!data/models/.gitkeep
# NOTE: do NOT ignore .agents/ - Antigravity needs to index it.
"""

FILES["Makefile"] = """dev:
\t@echo "Run backend:  cd backend && uvicorn app.main:app --reload"
\t@echo "Run frontend: cd frontend && npm run dev"

test:
\tcd backend && pytest -q

seed:
\tpython scripts/seed_db.py
"""

FILES["README.md"] = """# Cyber Risk Quantification & Investment Optimization

Prototype per PRD v2.1. See `AGENTS.md` for structure and `docs/specs/` for requirements.

## Run
    cd backend && python -m venv .venv && pip install -r requirements.txt && uvicorn app.main:app --reload
    cd frontend && npm install && npm run dev
"""

for spec in SPEC_NAMES:
    FILES[f"docs/specs/{spec}.md"] = (
        f"# Spec: {spec}\n\nSource: PRD section matching this module.\n\n"
        "## Requirements (copy the relevant FR-IDs and PRD paragraphs here)\n\n"
        "## Inputs / Outputs\n\n## Acceptance tests\n"
    )
for doc in ["formulas", "assumptions", "limitations"]:
    FILES[f"docs/methodology/{doc}.md"] = f"# {doc.capitalize()}\n\n(TODO)\n"
FILES["docs/decisions/ADR-001-sqlite-and-alembic.md"] = (
    "# ADR-001: SQLite + Alembic\nDecision: SQLite for the prototype, Alembic for non-destructive migrations. "
    "Postgres is a future option.\n"
)
for c in SAMPLE_CSVS:
    FILES[f"data/sample/{c}.csv"] = ""  # header row to be added in Slice 0

# --------------------------------------------------------------------------
# 4. Build it
# --------------------------------------------------------------------------
created, skipped = 0, 0


def write(path: Path, content: str) -> None:
    global created, skipped
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        skipped += 1
        return
    path.write_text(content, encoding="utf-8")
    created += 1


for d in DIRS:
    (ROOT / d).mkdir(parents=True, exist_ok=True)
for rel, content in FILES.items():
    write(ROOT / rel, content)
for rel, doc in PY_STUBS.items():
    write(ROOT / rel, f'"""{doc}"""\n')
for pkg in PACKAGES:
    write(ROOT / pkg / "__init__.py", "")

# .gitkeep in any directory that is still empty (so Git tracks it)
for d in DIRS:
    p = ROOT / d
    if p.is_dir() and not any(p.iterdir()):
        (p / ".gitkeep").touch()

print(f"Done. Created {created} files, skipped {skipped} that already existed.")
print("Next: copy your PRD into docs/, then open this folder in Antigravity.")
