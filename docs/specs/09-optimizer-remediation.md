# Spec: 09-optimizer-remediation

Source: PRD v2.1 Section 4 (FR-14), Section 5.4, Section 7.3, and Section 12.

## Requirements

### Mathematical Formulation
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

### Operational Rules
- **No budget overshoot**: The system shall never return a portfolio that exceeds the configured budget ($\sum c_i x_i \le B$).
- **Infeasibility reporting**: If constraints cannot be satisfied (e.g. mandatory controls exceed budget, conflicting rules), the system shall clearly report status `"Infeasible"`, explain the reason, and return zero spend.
- **Tail-risk metric comparison**: VaR-95% and CVaR-95% are compared before and after optimization where calculated. CVaR serves as a tail-risk metric for comparing scenarios in the initial prototype.
- **Recommendation rationale**: Each selected control includes an explainable rationale, and the overall response includes portfolio-level rationale.

## Inputs / Outputs

### Inputs
- `baseline_eal` (float, $\ge 0$): Modeled Expected Annual Loss before mitigation ($/year).
- `controls` (list[dict]): Candidate controls with `id`, `name`, `cost`, `effectiveness` or `eal_reduction`, and optional `dependencies`, `mandatory`, `excluded`.
- `budget` (float, $\ge 0$): Maximum expenditure limit ($).
- `mandatory_controls` (optional list/set of IDs): Controls required to be chosen.
- `excluded_controls` (optional list/set of IDs): Controls barred from selection.
- `dependencies` (optional dict/list of pairs): Prerequisite relationships.
- `baseline_var` (optional float): Baseline VaR-95% for tail-risk comparison.
- `baseline_cvar` (optional float): Baseline CVaR-95% for tail-risk comparison.

### Outputs
- `status`: `"Optimal"` or `"Infeasible"`.
- `is_feasible`: Boolean flag.
- `selected_controls`: List of chosen control dicts, enriched with recommendation rationales.
- `total_cost`: Total implementation spend ($\sum c_i x_i$).
- `remaining_budget`: Unspent budget ($B - \text{total\_cost}$).
- `baseline_eal`: Modeled baseline EAL ($).
- `residual_eal`: Modeled post-mitigation EAL ($).
- `estimated_eal_reduction`: Total EAL reduction achieved ($).
- `baseline_var` / `residual_var` / `var_reduction`: Tail-risk VaR comparison (where provided).
- `baseline_cvar` / `residual_cvar` / `cvar_reduction`: Tail-risk CVaR comparison (where provided).
- `rationale`: Executive summary explanation of the recommendation.
- `infeasibility_reason`: Clear diagnostic explanation if infeasible.

## Acceptance Tests
- `test_basic_knapsack_eal_minimization`: Verifies optimal 0/1 knapsack selection maximizing EAL reduction under budget limit.
- `test_mandatory_control_constraint`: Verifies required control is selected and remaining budget is allocated optimally.
- `test_excluded_control_constraint`: Verifies excluded control is never selected.
- `test_dependency_constraint`: Verifies child control is only selected if parent control is also selected.
- `test_infeasible_budget_exceeded_by_mandatory_control`: Verifies clear infeasibility reporting and zero spend when mandatory controls exceed budget.
- `test_infeasible_mandatory_depends_on_excluded`: Verifies conflicting constraint infeasibility reporting.
- `test_zero_budget_and_empty_portfolio`: Verifies graceful zero-budget handling with zero spend.
- `test_tail_risk_var_and_cvar_comparison`: Verifies VaR and CVaR before and after optimization comparison.
- `test_math_engine_wrapper_backwards_compatibility`: Verifies backward compatibility in `backend/app/engine/math_engine.py`.
