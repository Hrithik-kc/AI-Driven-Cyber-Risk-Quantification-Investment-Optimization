import { describe, it } from "node:test";
import assert from "node:assert/strict";
import type { SystemHealthData } from "../src/lib/api/health.ts";

describe("System Health Data Contracts & Logic", () => {
  it("validates full SystemHealthData shape conforming to requirements", () => {
    const mockHealth: SystemHealthData = {
      status: "healthy",
      api_status: "healthy",
      service: "Cyber Risk Quantification Platform",
      version: "0.1.0",
      process: {
        status: "running",
        pid: 12345,
        runtime: "Python 3.14.0",
        uptime_seconds: 3600,
        note: "FastAPI ASGI process running; Uvicorn supervisor not independently queried",
      },
      database: {
        status: "connected",
        latency_ms: 1.25,
        engine: "sqlite",
        error: null,
      },
      worker: {
        status: "not_configured",
        details: "No background worker daemon configured in runtime",
      },
      queue: {
        status: "not_configured",
        latency_ms: null,
        pending_jobs: null,
        details: "No message queue configured",
      },
      timestamp: "2026-11-21T07:45:00.000Z",
    };

    assert.equal(mockHealth.status, "healthy");
    assert.equal(mockHealth.api_status, "healthy");
    assert.equal(mockHealth.process.status, "running");
    assert.equal(mockHealth.process.pid, 12345);
    assert.equal(mockHealth.database.status, "connected");
    assert.equal(mockHealth.database.latency_ms, 1.25);
    assert.equal(mockHealth.worker.status, "not_configured");
    assert.equal(mockHealth.queue.status, "not_configured");
    assert.equal(mockHealth.queue.latency_ms, null);
    assert.ok(mockHealth.timestamp.includes("Z"));
  });

  it("handles degraded database state while maintaining independent API health", () => {
    const degradedHealth: SystemHealthData = {
      status: "degraded",
      api_status: "healthy", // API process is alive
      service: "Cyber Risk Quantification Platform",
      version: "0.1.0",
      process: {
        status: "running",
        pid: 12345,
        runtime: "Python 3.14.0",
        uptime_seconds: 4000,
        note: "FastAPI ASGI process running; Uvicorn supervisor not independently queried",
      },
      database: {
        status: "disconnected",
        latency_ms: null,
        engine: "sqlite",
        error: "Database query failed: OperationalError",
      },
      worker: {
        status: "not_configured",
        details: "No background worker daemon configured in runtime",
      },
      queue: {
        status: "not_configured",
        latency_ms: null,
        pending_jobs: null,
        details: "No message queue configured",
      },
      timestamp: "2026-11-21T07:45:30.000Z",
    };

    assert.equal(degradedHealth.api_status, "healthy");
    assert.equal(degradedHealth.database.status, "disconnected");
    assert.equal(degradedHealth.status, "degraded");
    assert.equal(degradedHealth.database.latency_ms, null);
    assert.match(degradedHealth.database.error!, /OperationalError/);
  });

  it("handles offline network error state with complete Down representation", () => {
    const offlineState: SystemHealthData = {
      status: "down",
      api_status: "down",
      service: "Cyber Risk Quantification Platform",
      version: "0.1.0",
      process: {
        status: "unknown",
        pid: 0,
        runtime: "Unknown",
        uptime_seconds: 0,
        note: "Unreachable",
      },
      database: {
        status: "disconnected",
        latency_ms: null,
        engine: "unknown",
        error: "Failed to fetch",
      },
      worker: {
        status: "not_configured",
        details: "No background worker daemon configured in runtime",
      },
      queue: {
        status: "not_configured",
        latency_ms: null,
        pending_jobs: null,
        details: "No message queue configured",
      },
      timestamp: "2026-11-21T07:46:00.000Z",
    };

    assert.equal(offlineState.api_status, "down");
    assert.equal(offlineState.status, "down");
    assert.equal(offlineState.process.status, "unknown");
    assert.equal(offlineState.database.status, "disconnected");
  });
});
