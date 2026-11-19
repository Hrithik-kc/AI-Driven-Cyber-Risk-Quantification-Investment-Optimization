/**
 * Security Integration Sources API Client (FR-22, FR-32).
 */

import { apiClient } from "./client";
import { SourcesHealthSummary } from "../types/api";

export async function getSourcesStatus(): Promise<SourcesHealthSummary> {
  return apiClient<SourcesHealthSummary>("api/integrations/sources/health/summary", {
    method: "GET",
  });
}

export async function listSources(): Promise<{ sources: unknown[]; total: number }> {
  return apiClient<{ sources: unknown[]; total: number }>("api/integrations/sources", {
    method: "GET",
  });
}

