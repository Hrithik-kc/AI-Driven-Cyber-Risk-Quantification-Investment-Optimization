import { apiClient } from "./client";
import { DataLabel } from "../types/api";

export interface AssetRecordItem {
  id?: number;
  asset_id: string;
  asset_type: string;
  criticality: "Critical" | "High" | "Medium" | "Low" | string;
  asset_value_inr: number;
  internet_exposed: boolean;
  owner?: string | null;
  service_id?: string | null;
  source: string;
  source_date?: string | null;
  data_label: DataLabel;
  is_current?: boolean;
}

export interface AssetListResponse {
  total: number;
  page: number;
  page_size: number;
  assets: AssetRecordItem[];
}

export interface AssetFilterParams {
  page?: number;
  page_size?: number;
  asset_type?: string;
  criticality?: string;
  internet_exposed?: boolean;
  service_id?: string;
  owner?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

export async function listAssets(filters: AssetFilterParams = {}): Promise<AssetListResponse> {
  const params = new URLSearchParams();
  if (filters.page) params.set("page", filters.page.toString());
  if (filters.page_size) params.set("page_size", filters.page_size.toString());
  if (filters.asset_type) params.set("asset_type", filters.asset_type);
  if (filters.criticality) params.set("criticality", filters.criticality);
  if (filters.internet_exposed !== undefined) {
    params.set("internet_exposed", filters.internet_exposed ? "true" : "false");
  }
  if (filters.service_id) params.set("service_id", filters.service_id);
  if (filters.owner) params.set("owner", filters.owner);
  if (filters.sort_by) params.set("sort_by", filters.sort_by);
  if (filters.sort_order) params.set("sort_order", filters.sort_order);

  const query = params.toString() ? `?${params.toString()}` : "";
  return apiClient<AssetListResponse>(`api/assets${query}`, { method: "GET" });
}

export async function getAsset(id: string): Promise<AssetRecordItem & { vulnerabilities?: unknown[] }> {
  return apiClient(`api/assets/${encodeURIComponent(id)}`, { method: "GET" });
}

export async function createAsset(data: Partial<AssetRecordItem>): Promise<AssetRecordItem> {
  return apiClient<AssetRecordItem>("api/assets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}
