# AI-Driven Cyber Risk Quantification & Investment Optimization Platform

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16%2B-black.svg)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0%2B-3178C6.svg)](https://www.typescriptlang.org/)
[![Pytest](https://img.shields.io/badge/Tests-359%20Passed-success.svg)](https://docs.pytest.org/)
[![License: Academic](https://img.shields.io/badge/License-Academic%20Evaluation-orange.svg)]()

> A financial decision-support platform that translates technical cybersecurity telemetry (vulnerabilities, CVSS, KEV catalog, asset values) into board-level financial risk distributions (Expected Annual Loss, Value-at-Risk, Conditional VaR) and prescribes mathematically optimal, budget-constrained security control portfolios using linear programming.

---

## Academic Context & Credits

- **Course:** Bachelor of Engineering (B.E.) — 5th Semester Mini-Project (2026)
- **Institution:** Department of Computer Science & Engineering, Sahyadri College of Engineering & Management, Mangaluru (Affiliated to Visvesvaraya Technological University - VTU, Belagavi)
- **Faculty Guide:** Mrs. Vidya V V (Assistant Professor, Dept. of CSE)
- **Project Team:**
  - **Hrithik** (Lead / Architecture)
  - **Nikhil** (Security Adapters & Platform Hardening)
  - **Prathamesh** (Full-Stack UI / Frontend Integration)
  - **Dhanush** (ML Models & Mathematical Simulation Engines)
- **Standard Currency:** Indian Rupees (INR - ₹) with standard fallback formatting ($ USD).

---

## Key Capabilities

1. **AI/ML Vulnerability Exploitation Prediction:**
   - Explainable `RandomForestRegressor` predicting annual Loss Event Frequency ($\text{LEF} \in [0.0, 1.0]$) using CVSS scores, CISA Known Exploited Vulnerabilities (KEV) indicators, and disclosure age.
   - Built-in **ML Drift Engine** tracking Population Stability Index (PSI) and Kolmogorov-Smirnov (KS) divergence.

2. **Compound Poisson-Lognormal Monte Carlo Simulation:**
   - Simulates **10,000 annual operating years** using Binomial event occurrence and Lognormal severity modeling.
   - Computes **Expected Annual Loss (EAL)**, **Value-at-Risk (VaR-95%)**, and **Conditional VaR (CVaR-95% / Expected Shortfall)**.
   - Generates the interactive **Loss Exceedance Curve (LEC)** plotting exceedance probability $P(\text{Loss} \ge x)$ against financial thresholds.

3. **Budget-Constrained Investment Optimization (0/1 Knapsack):**
   - Solved via **PuLP with HiGHS Integer Linear Programming (MILP)**.
   - Selects the optimal combination of defense controls (WAF, MFA, EDR, Patching, Training) that minimizes residual EAL within a CISO's budget limit.
   - Calculates **Return on Security Investment (ROSI)** and portfolio risk reduction percentages.

4. **NIST CSF 2.0 Governance & CMMI Maturity:**
   - Maps candidate controls to NIST CSF 2.0 core functions: `Identify (ID)`, `Protect (PR)`, `Detect (DE)`, `Respond (RS)`, and `Recover (RC)`.
   - Tracks CMMI 1–5 control maturity scores with audit evidence notes.

5. **Security Telemetry Adapters & CSV Ingestion:**
   - Ingests structured `assets.csv` and `vulnerabilities.csv` with strict schema validation and data provenance tagging (`observed`, `derived`, `simulated`, `user_provided`).
   - Connector schemas for SIEM, EDR, IAM, CSPM, and CISA Threat Intel feeds.

6. **Enterprise Security & Automated Reporting:**
   - Role-Based Access Control (RBAC: `Admin`, `Risk Analyst`, `Viewer`) with JWT/bcrypt authentication.
   - Multi-tenant data isolation (`tenant_id`).
   - HMAC SHA-256 signed outbound webhooks with strict SSRF filtering (blocks private subnets and NAT64 `64:ff9b::/96`).
   - Automated executive PDF and CSV report downloads with verification watermarks and legal disclaimers.

---

## Technology Stack

| Layer | Technologies | Role in System |
| :--- | :--- | :--- |
| **Backend API** | Python 3.12+, FastAPI, Pydantic v2 | High-performance asynchronous REST API, schema validation, security headers. |
| **Math Engine** | NumPy, SciPy | Pure mathematical logic: 10,000-draw Monte Carlo simulation, VaR/CVaR percentiles. |
| **AI / Machine Learning** | Scikit-Learn, Pandas | Explainable Random Forest LEF predictor, PSI/KS drift engine. |
| **Optimizer** | PuLP (HiGHS MILP Solver) | 0/1 Integer Knapsack optimization with dependencies and budget limits. |
| **Database & ORM** | SQLite (`cyber_risk.db`), SQLAlchemy 2.0+ | Zero-config embedded relational store with 21+ tables; PostgreSQL-ready. |
| **Frontend Framework** | Next.js 16+ (App Router), React 19 | Responsive dashboard architecture with 15 fully-rendered routes. |
| **Visualizations** | Recharts v3, Tailwind CSS v4, Lucide | Interactive Loss Exceedance LineCharts, Allocated EAL bar charts. |
| **Quality Assurance** | Pytest (359 tests), Node test runner | Unit, integration, security, and e2e test suites. |

---

## Architecture & Directory Layout

Strict architectural boundary: `API Layer` $\to$ `Service Orchestration` $\to$ `[Pure Engine, Ingestion, Adapters, Database]`

```
├── backend/
│   ├── app/
│   │   ├── engine/          # PURE calculation logic ONLY. Zero web/DB imports!
│   │   │   ├── math_engine.py      # Monte Carlo frequency-severity, EAL, VaR, Loss Exceedance Curve
│   │   │   ├── ml_model.py         # Random Forest LEF regressor
│   │   │   ├── ml_drift.py         # PSI & Kolmogorov-Smirnov drift monitoring
│   │   │   ├── roi.py              # ROSI calculation engine
│   │   │   ├── stress.py           # Macro stress testing multipliers
│   │   │   └── optimizer/          # PuLP/HiGHS 0/1 knapsack and MILP solver
│   │   ├── services/        # Orchestration layer (DB queries + engine calls)
│   │   ├── adapters/        # Security telemetry connectors (SIEM, EDR, IAM, CSPM, KEV)
│   │   ├── ingestion/       # CSV schemas, type validators, provenance taggers
│   │   ├── api/routes/      # Thin HTTP endpoints (FastAPI routers)
│   │   ├── database.py      # SQLite + SQLAlchemy session setup
│   │   ├── models.py        # 21+ SQLAlchemy relational models
│   │   └── main.py          # FastAPI application entry point
│   └── tests/               # 359 comprehensive Pytest tests
├── frontend/                # Next.js App Router application
│   ├── src/
│   │   ├── app/(dashboard)/ # 15 dashboard module pages
│   │   │   ├── overview/          # Board-level executive risk dashboard
│   │   │   ├── risk-analysis/     # Monte Carlo simulation & Loss Exceedance Curve
│   │   │   ├── investments/       # PuLP control budget optimizer
│   │   │   ├── assets/            # IT asset inventory management
│   │   │   ├── vulnerabilities/   # CVE finding catalog & CVSS distribution
│   │   │   ├── scenarios/         # 5 macro stress shock simulations
│   │   │   ├── governance/        # NIST CSF 2.0 mapping & CMMI maturity
│   │   │   ├── data-sources/      # Drag-and-drop CSV upload & adapter status
│   │   │   ├── reports/           # Executive PDF & CSV exports
│   │   │   ├── history/           # Historical EAL/VaR time-series audit
│   │   │   └── methodology/       # Formula reference & FAIR documentation
│   │   ├── components/      # UI cards, badges, navigation sidebar
│   │   └── lib/api/         # Typed API clients
│   └── tests/               # Frontend unit test suites
├── data/                    # Synthetic CSV datasets
├── docs/                    # Technical specifications, reports & PDF overview
└── scripts/                 # Utility scripts (reset DB, generate synthetic data)
```

---

## Quickstart Guide

### Prerequisites
- Python 3.12+ (with `pip`)
- Node.js 20+ (with `npm`)

### 1. Backend Setup & Startup
```bash
# Clone the repository
git clone https://github.com/Hrithik-kc/AI-Driven-Cyber-Risk-Quantification-Investment-Optimization.git
cd AI-Driven-Cyber-Risk-Quantification-Investment-Optimization

# Install backend dependencies
pip install -r requirements.txt

# Start the FastAPI server (Runs on port 8000)
python -m uvicorn backend.app.main:app --port 8000 --reload
```
* **Swagger API Documentation:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc API Documentation:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

### 2. Frontend Setup & Startup
Open a second terminal window:
```bash
cd frontend

# Install frontend dependencies
npm install

# Start the Next.js development server (Runs on port 3000)
npm run dev
```
* **Web Application:** [http://localhost:3000](http://localhost:3000)

---

## Testing & Quality Verification

Run the full automated test suites to verify system integrity:

```bash
# 1. Run all backend tests (359 passing tests)
python -m pytest backend/tests/ -q

# 2. Run frontend unit tests (9 passing tests)
cd frontend
npm test

# 3. Verify production build of all 15 Next.js routes
npm run build
```

---

## Data Ingestion & Synthetic Data Generation

The platform does not require live enterprise credentials to demonstrate. You can generate clean, realistic synthetic CSV datasets and upload them directly via the UI:

```bash
# 1. Reset database to an empty, clean schema
python scripts/reset_db.py

# 2. Generate synthetic asset and vulnerability CSVs
python scripts/generate_sample_data.py
```

This creates:
- `data/synthetic_assets.csv` (8 realistic servers and databases with financial values in ₹)
- `data/synthetic_vulnerabilities.csv` (8 CVEs with CVSS scores, KEV status, and asset mappings)

Navigate to **`/data-sources`** in the web app, drag and drop both CSVs, and select the `synthetic` data honesty label.

---

## Demonstration Walkthrough Script (for Evaluation / Viva)

1. **Step 1 — Ingest Telemetry (`/data-sources`):** Upload `synthetic_assets.csv` and `synthetic_vulnerabilities.csv`. Explain that assets define the **Financial Impact** while vulnerabilities define the **Exploitation Likelihood**.
2. **Step 2 — Risk Quantification (`/risk-analysis`):** Show the Random Forest predicted LEF, set Loss Magnitude Mean to ₹25,00,000, and click **Execute Simulation**. Review the **Expected Annual Loss (EAL)** and inspect the interactive **Loss Exceedance Curve** with VaR-95% and CVaR-95% vertical reference lines.
3. **Step 3 — Investment Optimization (`/investments`):** Enter a budget of ₹40,000. Run the PuLP Knapsack solver. Show how the algorithm selects the optimal controls (e.g. WAF + MFA) and achieves a positive Return on Security Investment (ROSI).
4. **Step 4 — Governance & Stress Testing (`/governance` & `/scenarios`):** Review NIST CSF 2.0 function progress and execute a Ransomware macro stress shock.
5. **Step 5 — Executive Reporting (`/reports`):** Download the verified Executive PDF Report complete with cryptographic watermarks and disclaimers.

---

## Project Documentation & Complete PDF Overview

A complete multi-page PDF project overview has been compiled and saved in the repository:
📄 **[PROJECT_COMPLETE_OVERVIEW.pdf](docs/reports/PROJECT_COMPLETE_OVERVIEW.pdf)**

---

## Data Honesty & Compliance Notice (PRD Section 3.2)

- Every metric and telemetry entry in this application carries an explicit data provenance tag: `observed`, `derived`, `simulated`, or `user_provided`.
- Synthetic data is never falsely presented as observed live telemetry.
- All risk numbers, EAL, VaR, and control recommendations are quantitative decision-support estimates and do not constitute legal guarantees of regulatory compliance or zero-incident immunity.
