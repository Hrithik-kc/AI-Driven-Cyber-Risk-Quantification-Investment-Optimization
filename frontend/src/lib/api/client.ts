/**
 * Core HTTP API Client.
 * Handles timeouts, network errors, and normalizes errors to {code, message, details}.
 */

import type { ApiErrorPayload } from "../types/api";

export class ApiClientError extends Error {
  public code: string;
  public details?: unknown;
  public status?: number;

  constructor(payload: ApiErrorPayload & { status?: number }) {
    super(payload.message);
    this.name = "ApiClientError";
    this.code = payload.code;
    this.details = payload.details;
    this.status = payload.status;
  }
}

const DEFAULT_TIMEOUT_MS = 15000;

export async function apiClient<T>(
  endpoint: string,
  options: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<T> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
  const url = `${baseUrl.replace(/\/$/, "")}/${endpoint.replace(/^\//, "")}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const headers = new Headers(options.headers || {});
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }

  // Automatically attach Authorization and X-Tenant-ID headers from client session if available
  if (typeof window !== "undefined") {
    const token =
      localStorage.getItem("cyberrisk_access_token") ||
      sessionStorage.getItem("cyberrisk_access_token");
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const tenantId =
      localStorage.getItem("cyberrisk_tenant_id") ||
      sessionStorage.getItem("cyberrisk_tenant_id");
    if (tenantId && !headers.has("X-Tenant-ID")) {
      headers.set("X-Tenant-ID", tenantId);
    }
  }

  try {
    const response = await fetch(url, {
      ...options,
      headers,
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    const contentType = response.headers.get("content-type");
    const isJson = contentType && contentType.includes("application/json");
    const body = isJson ? await response.json() : await response.text();

    if (!response.ok) {
      let code = `HTTP_${response.status}`;
      let message = response.statusText || "Request failed";
      let details: unknown = body;

      if (isJson && typeof body === "object" && body !== null) {
        const errorObj = body as Record<string, unknown>;
        if (typeof errorObj.detail === "string") {
          message = errorObj.detail;
        } else if (Array.isArray(errorObj.detail)) {
          // FastAPI validation error array
          message = errorObj.detail.map((d: { msg?: string }) => d.msg || "Invalid input").join("; ");
          details = errorObj.detail;
          code = "VALIDATION_ERROR";
        } else if (typeof errorObj.message === "string") {
          message = errorObj.message;
        }
        if (typeof errorObj.code === "string") {
          code = errorObj.code;
        }
      }

      throw new ApiClientError({
        code,
        message,
        details,
        status: response.status,
      });
    }

    return body as T;
  } catch (err: unknown) {
    clearTimeout(timeoutId);

    if (err instanceof ApiClientError) {
      throw err;
    }

    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError({
        code: "TIMEOUT",
        message: `Request timed out after ${timeoutMs}ms. Backend may be offline or unresponsive.`,
      });
    }

    const message = err instanceof Error ? err.message : "Network error occurred";
    throw new ApiClientError({
      code: "NETWORK_ERROR",
      message: `Failed to connect to backend at ${baseUrl}: ${message}`,
      details: err,
    });
  }
}

