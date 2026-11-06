# Spec: 09-optimizer-remediation

Source: PRD v2.1 Section 4 (FR-14, FR-28), Section 5.4, Section 5.9 (Remediation and Investment Optimization), Section 7.3, and Section 12.

## Requirements

### Part 1: Control Investment Optimization (FR-14)
Let $x_i \in \{0, 1\}$ represent whether candidate control $i$ is selected, $c_i$ its comparable cost, and $B$ the available budget.

- **Budget constraint**:
  $$\sum_{i} c_i x_i \le B$$

- **Optimization objective**:
  $$\min \text{Residual EAL} = \text{Baseline EAL} - \sum_{i} \Delta \text{EAL}_i \cdot x_i$$
  (equivalently: $\max \sum_{i} \Delta \text{EAL}_i \cdot x_i$)

- **Configured control constraints**:
  - Mandatory controls: $x_i = 1 \quad \forall i \in \text{Mandatory}$
  - Excluded controls: $x_i = 0 \quad \forall i \in \text{Excluded}$
  - Dependency constraints: $x_{\text{child}} \le x_{\text{parent}} \quad \forall (\text{child requires parent})$

### Part 2: Remediation Recommendations & Prioritization (FR-28)
- **Multi-Factor Priority Scoring**:
  Calculate finding priority score $P \in [0, 100]$ using documented, auditable weights:
  $$P_{\text{base}} = 0.40 \times \left(\frac{\text{CVSS}}{10} \times 100\right) + 0.25 \times (\text{KEV} \times 100) + 0.20 \times (\text{Exposed} \times 100) + 0.15 \times (\text{Criticality Weight} \times 100)$$
  Financial asset value scaling provides an additional tier adjustment for crown jewels.
- **Priority Bands**:
  - `Critical`: $P \ge 80$ (SLA: 48 hours)
  - `High`: $60 \le P < 80$ (SLA: 14 days)
  - `Medium`: $40 \le P < 60$ (SLA: 30 days)
  - `Low`: $P < 40$ (SLA: 90 days)
- **Actionable Remediation Types**:
  Recommend justified actions based on findings and evidence:
  - `patching`: Vendor software update addressing verified CVE.
  - `mitigation`: Compensating controls or WAF/EDR rules when patch unavailable.
  - `exposure_reduction`: Network segmentation or firewall rule adjustment removing internet exposure.
  - `control_investment`: Budgeted defensive controls selected from optimization portfolio.
- **Execution Status Tracking**:
  Track lifecycle status separately from recommendation: `pending`, `in_progress`, `accepted`, `rejected`, `completed`.
- **Traceable Rationale**:
  Provide plain-language justification, affected assets, cost/effort estimate, and risk reduction estimate.
- **Decision-Support Guardrail**:
  Include mandatory disclaimer: *"Outputs are decision-support estimates requiring qualified human review. Controls are never automatically applied."*

## Inputs / Outputs

### Inputs (Recommendation Generation)
- `budget` (float, $\ge 0$): Investment budget for control recommendations.
- `persist` (bool, default True): Whether to persist generated recommendations to database.
- `cve_records` (optional list of vulnerabilities): Vulnerabilities with CVSS, KEV, asset linkage.
- `assets` (optional list of assets): Assets with exposure, value, and criticality.
- `controls` (optional list of controls): Candidate defensive controls.

### Outputs
- `total_recommendations`: Total count.
- `priority_summary`: Breakdown by priority tier (`Critical`, `High`, `Medium`, `Low`).
- `action_summary`: Breakdown by action type (`patching`, `mitigation`, `exposure_reduction`, `control_investment`).
- `recommendations`: List of recommendation records:
  - `recommendation_id`: Unique identifier (e.g. `REC-VULN-001`, `REC-CTRL-01`).
  - `title`, `description`, `action_type`, `priority`, `priority_score`.
  - `asset_id`, `cve_id`, `control_id`.
  - `estimated_cost`, `estimated_risk_reduction`, `remediation_sla_days`.
  - `rationale`, `status`.
- `disclaimer`: Required decision-support notice.

## API Endpoints
- `POST /api/recommendations/generate`: Generate and optionally persist prioritized recommendations.
- `GET /api/recommendations`: Retrieve recommendations with optional filtering by `priority`, `action_type`, `status`, or `asset_id`.
- `PATCH /api/recommendations/{id}/status`: Update the execution lifecycle status of a recommendation.

## Acceptance Tests
- `backend/tests/unit/engine/test_prioritization.py`:
  - `test_calculate_finding_priority_score_critical_kev_exposed`: Maximum priority score verification.
  - `test_calculate_finding_priority_score_low_internal`: Low priority score verification.
  - `test_generate_vulnerability_remediations_sorting_and_slas`: SLA and sorting validation.
  - `test_rank_control_recommendations_efficiency_and_budget`: Cost-efficiency knapsack integration.
  - `test_empty_inputs_handling`: Graceful handling of empty inventories.
- `backend/tests/unit/services/test_recommendation_service.py`:
  - `test_generate_and_save_recommendations`: DB persistence and multi-factor recommendation creation.
  - `test_list_and_update_recommendation_status`: Status transitions (`pending` -> `in_progress` -> `completed`).
- `backend/tests/api/test_recommendations_api.py`:
  - `test_generate_recommendations_endpoint`: POST /generate verification.
  - `test_list_recommendations_endpoint`: GET /recommendations with filters.
  - `test_update_recommendation_status_endpoint`: PATCH status update.
  - `test_update_recommendation_invalid_status_returns_400`: 400 validation on invalid status.
  - `test_update_recommendation_nonexistent_returns_404`: 404 on missing recommendation ID.
