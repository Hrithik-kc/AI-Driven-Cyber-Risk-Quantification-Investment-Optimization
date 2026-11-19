# Spec: 11-governance-mapping

Source: PRD v2.1 Section 4 (FR-31), Section 5.11 (Governance and Framework Mapping), Section 6, and Section 12.

## Requirements

### PRD Section 5.11 Requirements
- **Selected Framework**: Implement NIST Cybersecurity Framework (CSF) 2.0 as the core governance reference, structuring outcomes under 6 Functions:
  - `GV`: Govern
  - `ID`: Identify
  - `PR`: Protect
  - `DE`: Detect
  - `RS`: Respond
  - `RC`: Recover
- **Reviewable Control Mappings**: Map control records and available security evidence to NIST CSF 2.0 Categories and Subcategories with explicit, reviewable rationale and evidence references.
- **Coverage Metrics**: Calculate coverage rates at the Function, Category, and overall framework levels:
  $$\text{Coverage Rate} = \frac{\text{Mapped Subcategories}}{\text{Total Subcategories}} \times 100\%$$
- **Gap Identification & Risk Linkage**:
  - Detect unmapped controls (controls with no framework assignment).
  - Detect framework gaps (uncovered Categories/Subcategories, especially in high-risk areas).
  - Detect missing evidence items.
  - Link potential gaps to relevant high-risk assets and remediation recommendations where data supports it.
- **Editable Mappings**: Allow mappings to be reviewed, updated, and persisted via API (`POST /api/framework/mappings`).
- **Compliance Disclaimer**:
  *Mandatory Rule*: Never claim automatic compliance, certification, or complete coverage from control names or assumptions alone. Every report and API output must display:
  > *"Notice: Framework mappings and coverage metrics are decision-support estimates. Not an automated certification or audit of compliance."*

## Inputs / Outputs

### Inputs (Mapping Creation / Update)
- `mapping_id` (str, unique): Unique identifier (e.g. `MAP-WAF-01`).
- `framework_control_or_outcome` (str): Valid NIST CSF 2.0 Function, Category, or Subcategory (e.g. `PR.IR-01`, `PR.AA`, `PR`).
- `control_id` (str): Candidate or implemented control identifier.
- `evidence_ref` (optional str): Reference to audit or operational evidence (e.g. `EVID-WAF-LOGS`).
- `mapping_rationale` (optional str): Human-auditable explanation of mapping relationship.
- `review_status` (str, default "review_required"): `mapped`, `review_required`, or `unmapped`.
- `implementation_status` (str, default "planned"): `implemented`, `in_progress`, `planned`, or `not_applicable`.

### Outputs
- **Taxonomy View** (`GET /api/framework/nist-csf-2`): Complete NIST CSF 2.0 taxonomy with 6 Functions, Categories, and Subcategories.
- **Mapping List** (`GET /api/framework/mappings`): Filterable list of stored mappings.
- **Coverage Report** (`GET /api/framework/coverage`):
  - `overall_coverage_pct`: Float percentage.
  - `total_subcategories`, `mapped_subcategories`.
  - `functions`: Per-function breakdown of coverage and categories.
  - `disclaimer`: Required compliance notice.
- **Gap Analysis** (`GET /api/framework/gaps`):
  - `total_gaps`: Count of uncovered categories/subcategories.
  - `gaps`: List of gaps with priority and affected functions.
  - `unmapped_controls`: Controls currently lacking framework mapping.
  - `missing_evidence_count`: Mappings lacking verification evidence.
- **Executive Summary** (`GET /api/framework/summary`): Unified executive dashboard view combining coverage, top gaps, and disclaimer.

## API Endpoints
- `GET /api/framework/nist-csf-2`: Taxonomy structure.
- `GET /api/framework/mappings`: List mapped controls.
- `POST /api/framework/mappings`: Create or update mapping.
- `GET /api/framework/coverage`: Compute governance coverage metrics.
- `GET /api/framework/gaps`: Identify gaps, unmapped controls, and missing evidence.
- `GET /api/framework/summary`: Unified executive governance summary.

## Acceptance Tests
- `backend/tests/unit/engine/test_governance.py`:
  - `test_load_nist_taxonomy`: Load and validate 6 NIST functions and subcategories.
  - `test_validate_framework_identifier`: Function, category, and subcategory validation.
  - `test_normalize_mapping_record`: Validation and enrichment of mapping payload.
  - `test_calculate_framework_coverage`: Function-level and global percentage calculation.
  - `test_identify_governance_gaps_and_unmapped_controls`: Detection of gaps and missing evidence.
- `backend/tests/unit/services/test_governance_service.py`:
  - `test_get_framework_taxonomy`: Taxonomy service resolution.
  - `test_create_and_list_mapping`: Persistence and retrieval.
  - `test_get_governance_coverage_and_summary`: Full report orchestration and disclaimer presence.
- `backend/tests/api/test_framework_api.py`:
  - `test_get_taxonomy_endpoint`: HTTP GET /nist-csf-2.
  - `test_list_mappings_endpoint`: HTTP GET /mappings.
  - `test_create_mapping_endpoint_valid`: HTTP POST /mappings success.
  - `test_create_mapping_endpoint_invalid_outcome_returns_400`: 400 Bad Request on invalid outcome code.
  - `test_get_coverage_endpoint`: HTTP GET /coverage.
  - `test_get_gaps_endpoint`: HTTP GET /gaps.
  - `test_get_summary_endpoint`: HTTP GET /summary.
