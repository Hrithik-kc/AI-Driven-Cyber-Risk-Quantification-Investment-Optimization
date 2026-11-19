import { apiClient } from "./client";

export interface ReportExportPayload {
  title?: string;
  assessment?: Record<string, unknown>;
  optimization?: Record<string, unknown>;
}

export async function exportReportCsv(payload: ReportExportPayload): Promise<Blob> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  const res = await fetch(`${baseUrl.replace(/\/$/, "")}/api/reports/export/csv`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`CSV export failed: ${res.statusText}`);
  }
  return res.blob();
}

export async function exportReportPdf(payload: ReportExportPayload): Promise<Blob> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  const res = await fetch(`${baseUrl.replace(/\/$/, "")}/api/reports/export/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`PDF export failed: ${res.statusText}`);
  }
  return res.blob();
}
