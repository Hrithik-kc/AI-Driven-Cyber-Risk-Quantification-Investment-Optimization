import { apiClient } from "./client";

export interface AssessmentRecordItem {
  id: number;
  timestamp: string;
  lef: number;
  lm_mean: number;
  lm_std: number;
  eal: number;
  var_95: number;
  cvar_95: number;
}

export interface ExceedancePoint {
  loss: number;
  exceedance_probability: number;
}

export interface ExceedanceResponse {
  eal: number;
  var_95: number;
  cvar_95: number;
  iterations: number;
  curve: ExceedancePoint[];
}

export async function getAssessmentsHistory(): Promise<AssessmentRecordItem[]> {
  return apiClient<AssessmentRecordItem[]>("api/assess/history", { method: "GET" });
}

export async function runNewAssessment(payload: {
  lef: number;
  lm_mean: number;
  lm_std: number;
}): Promise<{ eal: number; var_95: number; cvar_95: number; iterations: number; curve?: ExceedancePoint[] }> {
  return apiClient("api/assess", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getExceedanceCurve(payload?: {
  lef: number;
  lm_mean: number;
  lm_std: number;
}): Promise<ExceedanceResponse> {
  if (payload) {
    return apiClient<ExceedanceResponse>("api/assess/exceedance", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }
  return apiClient<ExceedanceResponse>("api/assess/exceedance", {
    method: "GET",
  });
}
