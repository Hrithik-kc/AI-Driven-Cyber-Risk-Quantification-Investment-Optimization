# Spec: 08-scenarios-stress

Source: PRD v2.1 Section 4, Section 5.8, Section 11.2, Appendix A (FR-27).

## Requirements

### FR-27: Stress Testing
- **Description:** Vary attack frequency, control effectiveness, and loss severity; compare baseline and stressed EAL, VaR/CVaR, residual risk, and drivers.
- **Priority:** Must

### PRD Section 5.8: Scenario Analysis and Stress Testing
- Allow users to enable/disable controls and modify budget, attack/event frequency, control effectiveness, loss severity, and supported business-impact assumptions.
- Recalculate relevant risk metrics from scenario inputs without requiring code edits.
- Support adverse stress cases, including:
  1. **Increased Threat Frequency:** Double annual cyber event frequency (2x baseline, capped at 1.0).
  2. **Reduced Control Effectiveness:** Reduce applicable control effectiveness by 50% (0.5x).
  3. **Increased Loss Severity:** Increase loss severity by 1.5x (LM mean * 1.5).
  4. **Combined Stress:** Simultaneously apply increased frequency (2x), reduced control effectiveness (50%), and increased loss severity (1.5x).
  5. **Control Failure:** Completely fail/disable designated critical security controls (effectiveness -> 0.0).
  6. **Custom Parameterized Scenarios:** User-configurable multipliers and failure lists.
- Compare baseline and stressed EAL, VaR-95%, CVaR-95%, absolute changes, and percentage changes.
- Handle zero baseline metrics without division errors.
- Ensure reproducibility: identical inputs and seed produce identical simulation results.
- Ensure original inputs are immutable.

## Inputs / Outputs

### Inputs
- **Baseline Risk Parameters:**
  - `lef` (float, 0.0–1.0): Loss Event Frequency (or loaded via `assessment_id`)
  - `lm_mean` (float, > 0): Loss magnitude mean in dollars
  - `lm_std` (float, >= 0): Loss magnitude lognormal sigma (default 1.0)
- **Controls:** list of `{id, name, effectiveness, cost, target}`
- **Scenarios:** list of `{scenario_type, name, description, frequency_multiplier, effectiveness_multiplier, severity_multiplier, failed_control_ids}`
- **Simulation Options:** `iterations` (int, default 10,000), `seed` (int, default 42)

### Outputs
- `baseline_metrics`: `{eal, var_95, cvar_95, effective_lef, effective_lm_mean, iterations, seed}`
- `scenarios`: list of:
  - `scenario_type`: string
  - `name`: string
  - `description`: string
  - `applied_parameters`: dictionary of stressed values
  - `stressed_metrics`: `{eal, var_95, cvar_95, effective_lef, effective_lm_mean}`
  - `absolute_changes`: `{delta_eal, delta_var_95, delta_cvar_95}`
  - `percentage_changes`: `{pct_change_eal, pct_change_var_95, pct_change_cvar_95}`
  - `warnings`: list of strings
- `summary`: `{baseline_eal, worst_case_scenario, max_eal_increase, max_cvar_increase, total_scenarios_evaluated}`
- `warnings`: list of strings

## Acceptance Tests
1. **Threat frequency doubling (2x):** verifies LEF is scaled by 2.0 and clamped to 1.0 if exceeding probability bounds with a clear warning.
2. **Control effectiveness halving (0.5x):** verifies control effectiveness is reduced by 50% and residual risk increases.
3. **Loss severity scaling (1.5x):** verifies LM mean increases by 1.5x and tail risk expands.
4. **Combined adverse stress:** verifies simultaneous application of frequency, control degradation, and severity shocks.
5. **Control failure:** verifies specified control IDs have effectiveness set to 0.0 and residual risk increases.
6. **Reproducibility:** verifies identical random seed produces identical results.
7. **Zero baseline handling:** verifies 0 baseline values return 0.0% change without ZeroDivisionError.
8. **Immutability:** verifies input objects are never mutated.
9. **API endpoint integration:** `POST /api/stress-tests/run` returns 200 with structured response, 400 for invalid inputs, 404 for missing assessment, 422 for schema violations.
