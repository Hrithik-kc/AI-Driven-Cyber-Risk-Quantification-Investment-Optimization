import { apiClient } from "./client";

export interface ControlItem {
  id: number | string;
  name: string;
  cost: number;
  effectiveness: number;
  rationale?: string | null;
}

export interface OptimizationResult {
  status: string;
  is_feasible: boolean;
  selected_controls: ControlItem[];
  total_cost: number;
  remaining_budget: number;
  baseline_eal: number;
  residual_eal: number;
  estimated_eal_reduction: number;
  risk_reduction?: number;
  baseline_var?: number | null;
  residual_var?: number | null;
  var_reduction?: number | null;
  baseline_cvar?: number | null;
  residual_cvar?: number | null;
  cvar_reduction?: number | null;
  rosi?: number;
  rationale?: string | null;
  infeasibility_reason?: string | null;
}

export interface RecommendationItem {
  id?: number | string;
  recommendation_id?: string;
  finding_id?: string;
  cve_id?: string;
  asset_id?: string;
  title?: string;
  action_type: string;
  description: string;
  priority: "Critical" | "High" | "Medium" | "Low" | string;
  estimated_cost_inr?: number;
  risk_reduction_eal?: number;
  status: "recommended" | "in_progress" | "completed" | "accepted_risk" | string;
  rationale?: string;
}

export interface RecommendationsResponse {
  total: number;
  recommendations: RecommendationItem[];
}

export async function optimizeInvestments(payload: {
  budget: number;
  baseline_eal?: number;
  mandatory_controls?: (string | number)[];
  excluded_controls?: (string | number)[];
}): Promise<OptimizationResult> {
  return apiClient<OptimizationResult>("api/optimize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function listRecommendations(filters: {
  status?: string;
  priority?: string;
  asset_id?: string;
} = {}): Promise<RecommendationsResponse> {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.asset_id) params.set("asset_id", filters.asset_id);

  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient<RecommendationsResponse>(`api/recommendations${query}`, { method: "GET" });
}

export async function updateRecommendationStatus(
  recommendationId: string,
  status: string
): Promise<unknown> {
  return apiClient(`api/recommendations/${encodeURIComponent(recommendationId)}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
}
