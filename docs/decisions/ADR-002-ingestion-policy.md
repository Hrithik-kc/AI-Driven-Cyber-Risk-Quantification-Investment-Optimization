# ADR-002: Ingestion Architecture, Validation, and Provenance Policy

## Status
Accepted (2026-11-03)

## Context
PRD v2.1 requires importing cybersecurity and business risk CSVs (`assets.csv`, `vulnerabilities.csv`, `incident_assumptions.csv`) with strict validation, security scrubbing, data provenance, deduplication, and versioning.

## Decisions

1. **Separation of Concerns (Clean Architecture)**:
   - `backend/app/ingestion/`: Pure declarative schemas and validation helpers using pandas (`dtype=str, keep_default_na=False`). No imports of FastAPI or SQLAlchemy.
   - `backend/app/services/ingestion_service.py`: Orchestrates transactions, raw file persistence, versioning, and database writes.
   - `backend/app/api/routes/data_upload.py`: Thin HTTP routing layer.

2. **Deduplication and Versioning**:
   - Every file content is hashed using SHA-256. If a file with identical SHA-256 has already been accepted for that dataset type, the API returns `status: "duplicate_dataset"` and performs no writes.
   - When new content arrives for an existing `(dataset_type, source_name)`, a new dataset record is created with `dataset_version = previous_version + 1`. The previous dataset is marked `superseded_by` and its normalized records have `is_current = False`.

3. **Additive Persistence & No Destructive Migrations**:
   - In SQLite, four new tables are created: `datasets`, `assets`, `vulnerabilities`, `incident_assumptions`. Existing tables (`assessments`, `controls`) remain untouched.

4. **Atomic Ingestion by Default**:
   - If any row-level or file-level error is detected, the entire upload is rejected (`allow_partial=False`).
   - If `allow_partial=True`, valid rows are accepted, and invalid rows are reported with line number and column.

5. **Allowed Controlled Values**:
   - `asset_type`: `server`, `workstation`, `database`, `cloud_resource`, `network_device`, `application` (case-insensitive).
   - `criticality`: `Critical`, `High`, `Medium`, `Low` (case-insensitive, accepts Tier 1–4).
   - `status` (vulnerability): `open`, `in_progress`, `mitigated`, `resolved`, `accepted`.

6. **Security & Data Honesty**:
   - Uploaded raw files are saved to `data/raw_uploads/{UTC}_{sha256[:12]}_{sanitized}.csv`. Paths are sanitized against directory traversal (`../`).
   - Private key blocks and credential headers (`password`, `api_key`) cause immediate file rejection and values are never echoed in logs or responses.
   - Currency is standardized to INR; non-annual frequencies and non-INR headers are explicitly rejected.

