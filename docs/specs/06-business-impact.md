# Spec: 06-business-impact

Source: PRD v2.1 Section 4 (FR-25), Section 5.6 (Business Impact and Operational Downtime), and Section 6.

## Requirements

### PRD Section 5.6 Requirements
- **Service Criticality and Dependencies**: Capture business-service criticality (Critical, High, Medium, Low) and dependency relationships between services and assets.
- **Outage Duration and Downtime Cost**: Represent outage duration (hours) and downtime cost per unit time (INR/hour) with explicit units and documented assumptions.
- **Direct vs. Downtime Loss Separation**: Support direct incident loss and downtime loss as separate components before computing total financial loss:
  $$\text{Gross Downtime Loss} = \text{Outage Duration (hours)} \times \text{Hourly Downtime Cost}$$
  $$\text{Total Loss} = \text{Direct Loss} + \text{Incremental Downtime Loss}$$
- **Double-Counting Safeguards**: Define how overlapping cost categories are handled. If downtime costs are already included in the baseline loss magnitude assumption (`already_in_loss_magnitude = True`), incremental downtime loss is zero:
  $$\text{Incremental Downtime Loss} = \begin{cases} 0 & \text{if already\_in\_loss\_magnitude} \\ \text{Gross Downtime Loss} & \text{otherwise} \end{cases}$$
- **Risk Simulation Integration**: Integrate resulting loss assumptions consistently into Monte Carlo simulation for baseline and integrated Expected Annual Loss (EAL), VaR-95%, and CVaR-95%.
- **Comparison across Assets and Services**: Allow comparison of exposure across assets, business services, and incident scenarios.

## Inputs / Outputs

### Inputs (`DirectImpactRequest`)
- `outage_hours` (float, $\ge 0$): Outage duration in hours.
- `hourly_cost` (float, $\ge 0$): Downtime cost per hour (INR).
- `direct_loss` (float, $\ge 0$, default 0.0): Direct incident loss (INR).
- `already_in_loss_magnitude` (bool, default False): Whether downtime cost is already subsumed in baseline loss magnitude.
- `cost_categories` (optional dict/list): Cost category breakdown (e.g. `lost_revenue`, `productivity_loss`, `reputation_damage`).
- `asset_id` (optional str): Associated asset ID.
- `service_id` (optional str): Associated business service ID.
- `criticality` (str, default "Medium"): Criticality level ("Critical", "High", "Medium", "Low").
- `integrate_risk` (bool, default False): Flag to trigger Monte Carlo risk distribution update.
- `lef` (optional float, $0 \le \text{lef} \le 1$): Loss Event Frequency.
- `base_lm_mean` (optional float, $> 0$): Baseline mean loss magnitude.
- `base_lm_std` (float, $\ge 0$, default 0.0): Lognormal sigma for loss magnitude.
- `iterations` (int, default 10,000): Number of Monte Carlo iterations.
- `random_seed` (optional int, default 42): Reproducibility seed.

### Outputs
- `impact`:
  - `asset_id`: Asset identifier.
  - `service_id`: Business service identifier.
  - `criticality`: Criticality classification.
  - `outage_hours`: Evaluated outage duration.
  - `hourly_cost`: Evaluated hourly downtime rate.
  - `gross_downtime_loss`: Outage hours $\times$ hourly cost.
  - `direct_loss`: Direct incident loss.
  - `incremental_downtime_loss`: Downtime loss added after double-counting check.
  - `total_financial_loss`: Direct loss + incremental downtime loss.
  - `double_counting_prevented`: Boolean flag.
  - `cost_categories`: Itemized cost components.
- `risk_integration` (optional):
  - `baseline_metrics`: `{"eal", "var_95", "cvar_95"}`.
  - `integrated_metrics`: `{"eal", "var_95", "cvar_95"}`.
  - `metric_changes`: `{"delta_eal", "delta_var", "delta_cvar"}`.

## API Endpoints
- `POST /api/business-impact/calculate`: Calculate direct downtime loss and optional risk integration.
- `GET /api/business-impact/services`: Retrieve active business services and dependency relationships.
- `GET /api/business-impact/summary`: Retrieve aggregated operational downtime losses across database assumptions.

## Acceptance Tests
- `backend/tests/unit/engine/test_business_impact.py`:
  - `test_calculate_downtime_loss_standard`: Standard outage $\times$ hourly calculation.
  - `test_calculate_downtime_loss_double_counting_prevention`: Deduplication when subsumed.
  - `test_calculate_downtime_loss_zero_values`: Zero-hour and zero-cost edge cases.
  - `test_calculate_downtime_loss_invalid_inputs`: Negative inputs validation.
  - `test_cost_categories_breakdown`: Category itemization and validation.
  - `test_calculate_asset_business_impact`: Asset criticality and service linkage.
  - `test_aggregate_business_impact`: Multi-asset portfolio summation.
  - `test_integrate_downtime_with_risk`: Monte Carlo distribution shift with incremental downtime.
  - `test_integrate_downtime_with_risk_already_subsumed`: No shift when downtime already subsumed.
- `backend/tests/unit/services/test_business_impact_service.py`:
  - `test_calculate_impact_direct_without_and_with_risk`: Service orchestration.
  - `test_calculate_impact_from_db_scenario`: DB assumption resolution and asset fallback.
  - `test_get_business_services_overview`: Service listing and dependency extraction.
- `backend/tests/api/test_business_impact_api.py`:
  - `test_calculate_business_impact_direct_success`: HTTP 200 verification.
  - `test_calculate_business_impact_double_counting_prevented`: API double counting flag.
  - `test_calculate_business_impact_with_risk_simulation`: End-to-end simulation.
  - `test_calculate_business_impact_negative_values_returns_422`: Schema validation.
  - `test_list_business_services`: HTTP GET /services.
  - `test_get_business_impact_summary`: HTTP GET /summary.
