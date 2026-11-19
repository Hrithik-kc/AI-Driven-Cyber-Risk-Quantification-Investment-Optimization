import { apiClient } from "./client";

export interface StressedMetrics {
  eal: number;
  var_95: number;
  cvar_95: number;
}

export interface StressedScenarioResult {
  scenario_type: string;
  name: string;
  description: string;
  applied_parameters: Record<string, unknown>;
  stressed_metrics: StressedMetrics;
  absolute_changes: {
    delta_eal: number;
    delta_var_95: number;
    delta_cvar_95: number;
  };
  percentage_changes: {
    pct_change_eal: number;
    pct_change_var_95: number;
    pct_change_cvar_95: number;
  };
  warnings?: string[];
}

export interface StressTestResponse {
  baseline_metrics: StressedMetrics;
  scenarios: StressedScenarioResult[];
  summary: {
    baseline_eal: number;
    worst_case_scenario?: { scenario_type: string; delta_eal: number };
    max_eal_increase: number;
    total_scenarios_evaluated: number;
  };
  warnings?: string[];
}

export interface ScenarioSimulateParams {
  scenario_name?: string;
  lef?: number;
  lm_mean?: number;
  lm_std?: number;
  control_ids_enabled?: (string | number)[];
  parameter_overrides?: Record<string, unknown>;
  iterations?: number;
  seed?: number;
}

export async function runStressTests(payload: {
  assessment_id?: number;
  lef?: number;
  lm_mean?: number;
  lm_std?: number;
  controls?: Array<{ id: number | string; name: string; effectiveness: number }>;
  scenarios?: Array<Record<string, unknown>>;
  iterations?: number;
  seed?: number;
}): Promise<StressTestResponse> {
  return apiClient<StressTestResponse>("api/stress-tests/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function simulateScenario(payload: ScenarioSimulateParams): Promise<{
  baseline_metrics: StressedMetrics;
  simulated_metrics: StressedMetrics;
  deltas: { delta_eal: number; delta_var: number };
}> {
  return apiClient("api/scenarios/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
