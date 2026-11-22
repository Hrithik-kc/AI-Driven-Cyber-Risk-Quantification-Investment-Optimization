/**
 * System Health Monitoring API Client (Super Admin Diagnostics).
 *
 * Provides typed access to real operational health diagnostics.
 */

import { apiClient } from "@/lib/api/client";

export interface ProcessHealthInfo {
  status: "running" | "stopped" | "unknown";
  pid: number;
  runtime: string;
  uptime_seconds: number;
  note: string;
}

export interface DatabaseHealthInfo {
  status: "connected" | "disconnected";
  latency_ms: number | null;
  engine: string;
  error: string | null;
}

export interface WorkerHealthInfo {
  status: "running" | "stopped" | "not_configured" | "unknown";
  details: string;
}

export interface QueueHealthInfo {
  status: "active" | "idle" | "not_configured" | "unknown";
  latency_ms: number | null;
  pending_jobs: number | null;
  details: string;
}

export interface SystemHealthData {
  status: "healthy" | "degraded" | "down";
  api_status: "healthy" | "degraded" | "down";
  service: string;
  version: string;
  process: ProcessHealthInfo;
  database: DatabaseHealthInfo;
  worker: WorkerHealthInfo;
  queue: QueueHealthInfo;
  timestamp: string;
}

/**
 * Fetch real system operational health from the protected Super Admin diagnostics route.
 */
export async function fetchSystemHealth(): Promise<SystemHealthData> {
  return apiClient<SystemHealthData>("api/v1/admin/system-health");
}
