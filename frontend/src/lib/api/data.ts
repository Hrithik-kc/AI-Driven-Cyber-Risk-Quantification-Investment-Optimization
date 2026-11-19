/**
 * Data Ingestion & Provenance API Client.
 */

import { apiClient } from "./client";
import { DatasetAuditRecord, UploadResponse } from "../types/api";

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

