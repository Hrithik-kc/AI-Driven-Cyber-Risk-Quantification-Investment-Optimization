import { apiClient } from "./client";

export interface NISTFunctionSummary {
  function_id: string;
  name: string;
  mapped_controls: number;
  total_categories: number;
  coverage_percentage: number;
}

export interface GovernanceCoverageResponse {
  total_nist_outcomes: number;
  total_mapped: number;
  overall_coverage_pct: number;
  functions: Record<string, NISTFunctionSummary>;
}

export interface FrameworkMappingItem {
  id?: number;
  mapping_id: string;
  framework_control_or_outcome: string;
  control_id: string;
  evidence_ref?: string | null;
  mapping_rationale?: string | null;
  review_status: "mapped" | "unmapped" | "evidence_missing" | "review_required" | string;
  implementation_status: "implemented" | "in_progress" | "planned" | "not_implemented" | string;
  source?: string;
  updated_at?: string;
}

export interface GovernanceGapsResponse {
  total_gaps: number;
  unmapped_controls_count: number;
  missing_evidence_count: number;
  critical_risk_unmapped_assets?: number;
  gaps: Array<{
    id: string;
    gap_type: string;
    description: string;
    severity: string;
    recommended_action: string;
  }>;
}

export interface GovernanceSummaryResponse {
  framework_name: string;
  version: string;
  total_controls_in_scope: number;
  total_mappings: number;
  coverage_percentage: number;
  status: string;
  review_breakdown: Record<string, number>;
  function_coverage: Record<string, number>;
}

export async function getGovernanceSummary(): Promise<GovernanceSummaryResponse> {
  return apiClient<GovernanceSummaryResponse>("api/framework/summary", { method: "GET" });
}

export async function syncFramework(): Promise<GovernanceSummaryResponse> {
  return apiClient<GovernanceSummaryResponse>("api/framework/sync", { method: "POST" });
}

export async function getGovernanceCoverage(): Promise<GovernanceCoverageResponse> {
  return apiClient<GovernanceCoverageResponse>("api/framework/coverage", { method: "GET" });
}

export async function getGovernanceGaps(): Promise<GovernanceGapsResponse> {
  return apiClient<GovernanceGapsResponse>("api/framework/gaps", { method: "GET" });
}

export async function listFrameworkMappings(filters: {
  function_id?: string;
  review_status?: string;
  implementation_status?: string;
} = {}): Promise<{ total: number; mappings: FrameworkMappingItem[] }> {
  const params = new URLSearchParams();
  if (filters.function_id) params.set("function_id", filters.function_id);
  if (filters.review_status) params.set("review_status", filters.review_status);
  if (filters.implementation_status) params.set("implementation_status", filters.implementation_status);

  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient(`api/framework/mappings${query}`, { method: "GET" });
}
