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

export async function getAssessmentsHistory(): Promise<AssessmentRecordItem[]> {
  return apiClient<AssessmentRecordItem[]>("api/dashboard", { method: "GET" });
}

export async function runNewAssessment(payload: {
  lef: number;
  lm_mean: number;
  lm_std: number;
}): Promise<{ eal: number; var_95: number; cvar_95: number; iterations: number }> {
  return apiClient("api/assess", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
