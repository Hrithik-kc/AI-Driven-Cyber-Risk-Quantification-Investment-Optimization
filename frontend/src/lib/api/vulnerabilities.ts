import { apiClient } from "./client";
import { DataLabel } from "../types/api";

export interface VulnerabilityRecordItem {
  id?: number;
  cve_id: string;
  asset_id: string;
  cvss_score: number | null;
  known_exploited: boolean;
  status: "open" | "in_progress" | "resolved" | string;
  source: string;
  source_date?: string | null;
  data_label: DataLabel;
  is_current?: boolean;
}

export interface VulnerabilityListResponse {
  total: number;
  page: number;
  page_size: number;
  vulnerabilities: VulnerabilityRecordItem[];
}

export interface VulnerabilityFilterParams {
  page?: number;
  page_size?: number;
  cve_id?: string;
  asset_id?: string;
  cvss_min?: number;
  cvss_max?: number;
  known_exploited?: boolean;
  status?: string;
  source?: string;
  severity?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

export async function listVulnerabilities(
  filters: VulnerabilityFilterParams = {}
): Promise<VulnerabilityListResponse> {
  const params = new URLSearchParams();
  if (filters.page) params.set("page", filters.page.toString());
  if (filters.page_size) params.set("page_size", filters.page_size.toString());
  if (filters.cve_id) params.set("cve_id", filters.cve_id);
  if (filters.asset_id) params.set("asset_id", filters.asset_id);
  if (filters.cvss_min !== undefined) params.set("cvss_min", filters.cvss_min.toString());
  if (filters.cvss_max !== undefined) params.set("cvss_max", filters.cvss_max.toString());
  if (filters.known_exploited !== undefined) {
    params.set("known_exploited", filters.known_exploited ? "true" : "false");
  }
  if (filters.status) params.set("status", filters.status);
  if (filters.source) params.set("source", filters.source);
  if (filters.severity) params.set("severity", filters.severity);
  if (filters.sort_by) params.set("sort_by", filters.sort_by);
  if (filters.sort_order) params.set("sort_order", filters.sort_order);

  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient<VulnerabilityListResponse>(`api/vulnerabilities${query}`, { method: "GET" });
}

export async function getVulnerability(id: string): Promise<VulnerabilityRecordItem> {
  return apiClient<VulnerabilityRecordItem>(`api/vulnerabilities/${encodeURIComponent(id)}`, {
    method: "GET",
  });
}
