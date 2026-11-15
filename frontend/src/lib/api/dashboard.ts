/**
 * Dashboard & Analytics API Client (FR-01, FR-29, FR-30).
 */

import { apiClient } from "./client";
import {
  ExecutiveDashboardResponse,
  OverviewDashboardResponse,
  TechnicalDashboardResponse,
} from "../types/api";

export async function getOverviewDashboard(): Promise<OverviewDashboardResponse> {
  return apiClient<OverviewDashboardResponse>("api/dashboard/overview", {
    method: "GET",
  });
}

export async function getExecutiveDashboard(
  assessmentId?: number,
  scenarioId?: string
): Promise<ExecutiveDashboardResponse> {
  const params = new URLSearchParams();
  if (assessmentId !== undefined && assessmentId !== null) {
    params.set("assessment_id", assessmentId.toString());
  }
  if (scenarioId) {
    params.set("scenario_id", scenarioId);
  }
  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient<ExecutiveDashboardResponse>(`api/dashboard/executive${query}`, {
    method: "GET",
  });
}

export interface TechnicalDashboardFilters {
  page?: number;
  pageSize?: number;
  criticality?: string;
  internetExposed?: boolean;
  cveId?: string;
  isKev?: boolean;
  source?: string;
}

export async function getTechnicalDashboard(
  filters: TechnicalDashboardFilters = {}
): Promise<TechnicalDashboardResponse> {
  const params = new URLSearchParams();
  if (filters.page) params.set("page", filters.page.toString());
  if (filters.pageSize) params.set("page_size", filters.pageSize.toString());
  if (filters.criticality) params.set("criticality", filters.criticality);
  if (filters.internetExposed !== undefined) {
    params.set("internet_exposed", filters.internetExposed ? "true" : "false");
  }
  if (filters.cveId) params.set("cve_id", filters.cveId);
  if (filters.isKev !== undefined) {
    params.set("is_kev", filters.isKev ? "true" : "false");
  }
  if (filters.source) params.set("source", filters.source);

  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient<TechnicalDashboardResponse>(`api/dashboard/technical${query}`, {
    method: "GET",
  });
}

