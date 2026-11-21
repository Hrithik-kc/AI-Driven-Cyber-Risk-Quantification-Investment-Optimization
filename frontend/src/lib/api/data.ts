/**
 * Data Ingestion & Provenance API Client.
 */

import { apiClient } from "./client";
import { DatasetAuditRecord, UploadResponse } from "../types/api";

export interface ResetDataOptions {
  scope?: "calculations" | "factory";
  preserve_controls?: boolean;
  preserve_inventory?: boolean;
  reseed_sample_data?: boolean;
}

export interface ResetDataResponse {
  status: string;
  message: string;
  cleared_tables: Record<string, number>;
  reseeded: boolean;
  timestamp: string;
}

export async function uploadDataset(formData: FormData): Promise<UploadResponse> {
  return apiClient<UploadResponse>("api/data/upload", {
    method: "POST",
    body: formData,
  });
}

export async function listDatasets(): Promise<DatasetAuditRecord[]> {
  return apiClient<DatasetAuditRecord[]>("api/data/datasets", {
    method: "GET",
  });
}

export async function getDataset(id: number): Promise<DatasetAuditRecord> {
  return apiClient<DatasetAuditRecord>(`api/data/datasets/${id}`, {
    method: "GET",
  });
}

export async function resetPlatformData(
  options: ResetDataOptions = { preserve_controls: true, reseed_sample_data: false }
): Promise<ResetDataResponse> {
  return apiClient<ResetDataResponse>("api/data/reset", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(options),
  });
}

