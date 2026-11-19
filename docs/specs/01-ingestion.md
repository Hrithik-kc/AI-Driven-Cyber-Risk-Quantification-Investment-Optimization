# Spec: 01-ingestion
Source: PRD v2.1 Section 4 (FR-02, FR-03, FR-04, FR-19), Section 5.1 (Data Ingestion & Preparation), Section 6, 9, 10, 11.

## Requirements
- **FR-02 (CSV Data Upload):** Accept documented CSV formats for assets, vulnerabilities, incident assumptions. Support multipart upload with source metadata and explicit honesty labels.
- **FR-03 (Validation & Cleaning):** Validate schema, types, ranges, required fields, duplicate keys, currency/time units, unknown references; actionable row-level feedback.
- **FR-04 (Data Provenance):** Record source name/type, import timestamp (UTC), SHA-256 hash, dataset version, and mandatory `data_label` (`observed`, `user_provided`, `synthetic`, `predicted`).
- **FR-19 (Error Handling):** Actionable messages for failed imports; never leak stack traces or secrets; atomic validation policy by default.

## Supported Schemas & Column Rules

### 1. `assets.csv`
- `asset_id`: Required string, unique identifier.
- `asset_type`: Required string from: `server`, `workstation`, `database`, `cloud_resource`, `network_device`, `application`.
- `criticality`: Required scale: `Critical`, `High`, `Medium`, `Low` (also maps Tier 1–4).
- `asset_value_inr`: Required non-negative finite float (₹).
- `internet_exposed`: Boolean (`true/false`, `yes/no`, `1/0`).
- `owner`: Optional string.
- `service_id`: Optional string (warns unverified until business services imported).
- `source`: String (defaults to upload `source_name`).
- `source_date`: ISO-8601 UTC date/datetime; rejected if in the future; warning if > 168 hours old.

### 2. `vulnerabilities.csv`
- `cve_id`: Required string matching regex `^CVE-\d{4}-\d{4,}$`.
- `asset_id`: Required string; MUST exist in active `assets` inventory (explicit match only, no silent inference).
- `cvss_score`: Optional float, 0.0 to 10.0.
- `known_exploited`: Boolean (`true/false`, `yes/no`, `1/0`).
- `status`: Required string from: `open`, `in_progress`, `mitigated`, `resolved`, `accepted`.
- `source`, `source_date`: As for assets.
- Duplicate key check: `(cve_id, asset_id)` unique in file.

### 3. `incident_assumptions.csv`
- `scenario_id`: Required unique string.
- `event_frequency_per_year`: Required non-negative float. Warning if > 365 events/year (potential unit error).
- `loss_magnitude_inr`: Required non-negative finite float (₹).
- `source_or_rationale`: Required non-empty string explaining assumption origin.
- `source`, `source_date`: Optional.

## Error Codes & Semantics

| Code | Severity | Description & Fix Action |
| :--- | :--- | :--- |
| `MISSING_FILENAME` | error | Upload filename missing; supply a valid filename. |
| `INVALID_EXTENSION` | error | Non-.csv extension; upload `.csv` files only. |
| `INVALID_CONTENT_TYPE`| error | Executable or prohibited MIME type rejected. |
| `EMPTY_FILE` | error | File has 0 bytes or only whitespace; provide populated CSV. |
| `HEADER_ONLY_FILE` | error | CSV contains header but no data rows. |
| `FILE_OVERSIZED` | error | Exceeds MAX_UPLOAD_MB (default 10MB). |
| `ENCODING_ERROR` | error | Non-UTF8 or binary sequence; encode file as UTF-8. |
| `DUPLICATE_HEADER` | error | Column name repeated in CSV header row. |
| `SUSPECTED_SECRET_HEADER` | error | Header matches secret pattern (`api_key`, `password`); remove credentials before upload. |
| `SECRET_CONTENT_DETECTED` | error | Cell contains private key block; remove secret keys. |
| `FORBIDDEN_CURRENCY_UNIT` | error | Header contains `_usd`, `_eur`; use platform standard `_inr`. |
| `FORBIDDEN_FREQUENCY_UNIT` | error | Header contains non-annual frequency (`_per_month`); annualize rate. |
| `MISSING_REQUIRED_COLUMN` | error | Header missing required column; add missing column. |
| `UNKNOWN_COLUMN` | warning | Extra unrecognized column ignored. |
| `MISSING_REQUIRED_FIELD` | error | Row has blank value for required column. |
| `INVALID_BOOLEAN` | error | Value cannot be parsed as boolean (`true/false/yes/no/1/0`). |
| `INVALID_DATE_FORMAT` | error | Value is not valid ISO-8601 date. |
| `FUTURE_DATE` | error | source_date is in the future. |
| `STALE_DATA` | warning | source_date older than freshness threshold (168 hours). |
| `DUPLICATE_KEY_IN_FILE` | error | Primary key repeated in the same file. |
| `UNKNOWN_ASSET_REFERENCE` | error | Vulnerability asset_id does not exist in active assets table. |
| `SERVICE_UNVERIFIED` | warning | service_id referenced before services table is imported. |
| `HIGH_FREQUENCY_WARNING` | warning | event_frequency_per_year > 365. |
| `MISSING_RATIONALE` | error | Incident assumption missing mandatory source/rationale. |

## Ingestion Policies
- **Atomic by default:** Any error rejects the entire upload (0 records written).
- **Partial upload (`allow_partial=true`):** Valid rows imported; invalid rows rejected with line numbers.
- **Deduplication:** Matching SHA-256 for same dataset type returns `duplicate_dataset` (idempotent).
- **Versioning:** New content for existing `source_name` increments `dataset_version` and marks prior dataset superseded.
- **Raw Storage:** Files safely written to `data/raw_uploads/{UTC}_{sha256[:12]}_{sanitized}.csv` with directory traversal prevention.
