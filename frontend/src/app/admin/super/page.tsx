"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { apiClient } from "@/lib/api/client";
import { fetchSystemHealth, SystemHealthData } from "@/lib/api/health";
import {
  Building2,
  Users,
  Shield,
  Plus,
  Key,
  RefreshCw,
  LogOut,
  Activity,
  Server,
  Database,
  Cpu,
  Clock,
  Layers,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
} from "lucide-react";

interface Tenant {
  tenant_id: string;
  name: string;
  slug: string;
  status: string;
  tier: string;
  created_at: string;
}

interface UserItem {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

function formatUTC(isoString?: string | null): string {
  if (!isoString) return "N/A";
  try {
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return isoString;
    return d.toISOString().replace("T", " ").replace(/\.\d{3}Z$/, " UTC");
  } catch {
    return isoString;
  }
}

function formatUptime(seconds?: number): string {
  if (seconds == null || isNaN(seconds)) return "N/A";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  const mins = Math.floor(seconds / 60);
  const secs = Math.round(seconds % 60);
  if (mins < 60) return `${mins}m ${secs}s`;
  const hours = Math.floor(mins / 60);
  const remMins = mins % 60;
  return `${hours}h ${remMins}m`;
}

export default function SuperAdminPage() {
  const { user, logout } = useAuth();
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [users, setUsers] = useState<UserItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [newOrgName, setNewOrgName] = useState("");
  const [newOrgSlug, setNewOrgSlug] = useState("");
  const [newOrgTier, setNewOrgTier] = useState("enterprise");
  const [message, setMessage] = useState<string | null>(null);

  // System Health Monitoring State
  const [healthData, setHealthData] = useState<SystemHealthData | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [healthLastChecked, setHealthLastChecked] = useState<string | null>(null);

  const fetchHealth = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    try {
      const data = await fetchSystemHealth();
      setHealthData(data);
      setHealthLastChecked(new Date().toISOString());
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : "Failed to reach system health endpoint";
      setHealthError(errMsg);
      // Retain last known state or construct explicit Down representation
      setHealthData((prev) =>
        prev
          ? { ...prev, api_status: "down", status: "down" }
          : {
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
                error: errMsg,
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
              timestamp: new Date().toISOString(),
            }
      );
      setHealthLastChecked(new Date().toISOString());
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const fetchData = async () => {
    setIsLoading(true);
    try {
      const [tenantsRes, usersRes] = await Promise.allSettled([
        apiClient<{ tenants: Tenant[]; total: number }>("api/v1/tenants?page_size=50"),
        apiClient<{ users: UserItem[]; total: number }>("api/v1/users?page_size=50"),
      ]);

      if (tenantsRes.status === "fulfilled") {
        setTenants(tenantsRes.value.tenants || []);
      }
      if (usersRes.status === "fulfilled") {
        setUsers(usersRes.value.users || []);
      }
    } catch {
      // Fallback
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    fetchHealth();
  }, [fetchHealth]);

  const handleRefreshAll = () => {
    fetchData();
    fetchHealth();
  };

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrgName || !newOrgSlug) return;

    try {
      await apiClient("api/v1/tenants", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newOrgName,
          slug: newOrgSlug,
          tier: newOrgTier,
        }),
      });
      setMessage(`Organization '${newOrgName}' successfully provisioned.`);
      setNewOrgName("");
      setNewOrgSlug("");
      fetchData();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setMessage(`Error: ${err.message}`);
      }
    }
  };

  // Derive visual status properties
  const isApiHealthy = healthData?.api_status === "healthy";
  const isDbConnected = healthData?.database.status === "connected";
  const isProcessRunning = healthData?.process.status === "running";
  const overallState =
    !isApiHealthy || healthError
      ? "OFFLINE"
      : !isDbConnected
      ? "DEGRADED"
      : "ALL SYSTEMS OPERATIONAL";

  return (
    <div className="min-h-screen bg-surface text-on-surface p-6 lg:p-8">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-outline pb-4 mb-8 gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Shield className="h-6 w-6 text-primary" />
            <h1 className="font-label text-label-xl font-bold tracking-wider text-on-surface">
              SUPER ADMIN PORTAL
            </h1>
          </div>
          <p className="font-label text-label-sm text-on-surface-variant">
            Multi-Tenant Enterprise Administration & Global Platform Control
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <div className="font-label text-label-sm font-semibold text-primary">
              {user?.email || "admin@cyberrisk.local"}
            </div>
            <div className="font-mono text-label-xs text-on-surface-variant">
              ROLE: SUPER_ADMIN
            </div>
          </div>
          <button
            type="button"
            onClick={handleRefreshAll}
            className="p-2 border border-outline rounded-xs bg-surface-container hover:text-primary transition-colors"
            title="Refresh All Data"
          >
            <RefreshCw className={`h-4 w-4 ${isLoading || healthLoading ? "animate-spin" : ""}`} />
          </button>
          <Link
            href="/overview"
            className="px-3 py-1.5 border border-outline rounded-xs bg-surface-container hover:border-primary font-label text-label-sm"
          >
            Cyber Risk Portal
          </Link>
          <button
            type="button"
            onClick={() => logout()}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-error-container text-on-error-container border border-error rounded-xs font-label text-label-sm hover:opacity-90"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Logout</span>
          </button>
        </div>
      </div>

      {message && (
        <div className="mb-6 p-3 bg-primary-container border border-primary text-on-primary-container rounded-xs font-label text-label-sm">
          {message}
        </div>
      )}

      {/* Overview Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Total Organizations</span>
            <Building2 className="h-5 w-5 text-primary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{tenants.length}</div>
          <div className="text-label-xs text-primary mt-1 font-label">Active Logical Partitions</div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Global Users</span>
            <Users className="h-5 w-5 text-secondary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{users.length}</div>
          <div className="text-label-xs text-secondary mt-1 font-label">Multi-User RBAC Identities</div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Security Enforcement</span>
            <Key className="h-5 w-5 text-primary" />
          </div>
          <div className="text-base font-bold font-mono text-on-surface">PBKDF2 + JWT-HS256</div>
          <div className="text-label-xs text-on-surface-variant mt-1 font-label">Token Blocklist Active</div>
        </div>
      </div>

      {/* ========================================================================= */}
      {/* SYSTEM HEALTH MONITORING SECTION                                          */}
      {/* ========================================================================= */}
      <div className="bg-surface-container-low border border-outline rounded-xs p-5 mb-8">
        {/* Section Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-outline-variant pb-3 mb-4 gap-3">
          <div className="flex items-center gap-2.5">
            <Activity className="h-5 w-5 text-primary" />
            <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
              SYSTEM HEALTH MONITORING
            </h2>
            <span
              className={`px-2 py-0.5 rounded-xs font-mono text-[11px] font-bold border ${
                overallState === "ALL SYSTEMS OPERATIONAL"
                  ? "bg-primary-container text-on-primary-container border-primary"
                  : overallState === "DEGRADED"
                  ? "bg-warning-container text-on-warning-container border-warning"
                  : "bg-error-container text-on-error-container border-error"
              }`}
            >
              {overallState}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="font-mono text-label-xs text-on-surface-variant">
              LAST CHECK:{" "}
              <span className="text-on-surface font-semibold">
                {formatUTC(healthData?.timestamp || healthLastChecked)}
              </span>
            </span>
            <button
              type="button"
              onClick={fetchHealth}
              disabled={healthLoading}
              className="flex items-center gap-1.5 px-2.5 py-1 bg-surface-container border border-outline hover:border-primary rounded-xs font-label text-label-xs text-on-surface transition-colors disabled:opacity-50"
              title="Re-run operational health check"
            >
              <RefreshCw className={`h-3.5 w-3.5 text-primary ${healthLoading ? "animate-spin" : ""}`} />
              <span>Refresh Health</span>
            </button>
          </div>
        </div>

        {healthError && (
          <div className="mb-4 p-3 bg-error-container border border-error text-on-error-container rounded-xs font-label text-label-xs flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 text-error" />
            <span>
              <strong>Operational Alert:</strong> {healthError}. Backend API appears unreachable. Verify backend server on port 8000.
            </span>
          </div>
        )}

        {/* 6 Health Indicator Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* 1. Backend API Status */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Server className="h-4 w-4 text-primary" />
                Backend API
              </span>
              <span
                className={`px-2 py-0.5 rounded-xs font-mono text-[11px] font-bold border ${
                  isApiHealthy
                    ? "bg-primary-container text-on-primary-container border-primary"
                    : "bg-error-container text-on-error-container border-error"
                }`}
              >
                {isApiHealthy ? "Healthy" : "Down"}
              </span>
            </div>
            <div className="font-mono text-label-sm text-on-surface font-semibold">
              {isApiHealthy ? "HTTP 200 · Responding" : "Connection Refused / Timeout"}
            </div>
            <div className="font-label text-[11px] text-on-surface-variant mt-1">
              Endpoint: /api/v1/admin/system-health
            </div>
          </div>

          {/* 2. FastAPI/Uvicorn Process */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Cpu className="h-4 w-4 text-secondary" />
                Application Process
              </span>
              <span
                className={`px-2 py-0.5 rounded-xs font-mono text-[11px] font-bold border ${
                  isProcessRunning
                    ? "bg-primary-container text-on-primary-container border-primary"
                    : "bg-error-container text-on-error-container border-error"
                }`}
              >
                {healthData?.process.status === "running" ? "Running" : healthData?.process.status || "Unknown"}
              </span>
            </div>
            <div className="font-mono text-label-sm text-on-surface font-semibold truncate">
              {isProcessRunning
                ? `PID: ${healthData?.process.pid} · Uptime: ${formatUptime(healthData?.process.uptime_seconds)}`
                : "Process Unreachable"}
            </div>
            <div
              className="font-label text-[11px] text-on-surface-variant mt-1 truncate"
              title={healthData?.process.note || "Uvicorn supervisor not independently queried"}
            >
              {healthData?.process.note || "Uvicorn supervisor not independently queried"}
            </div>
          </div>

          {/* 3. Database Connectivity */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Database className="h-4 w-4 text-primary" />
                Database Connectivity
              </span>
              <span
                className={`px-2 py-0.5 rounded-xs font-mono text-[11px] font-bold border ${
                  isDbConnected
                    ? "bg-primary-container text-on-primary-container border-primary"
                    : "bg-error-container text-on-error-container border-error"
                }`}
              >
                {isDbConnected ? "Connected" : "Disconnected"}
              </span>
            </div>
            <div className="font-mono text-label-sm text-on-surface font-semibold">
              {isDbConnected
                ? `Ping: ${healthData?.database.latency_ms ?? 0} ms (${healthData?.database.engine?.toUpperCase()})`
                : healthData?.database.error || "Query check failed"}
            </div>
            <div className="font-label text-[11px] text-on-surface-variant mt-1">
              Probe: SELECT 1 (Non-blocking query)
            </div>
          </div>

          {/* 4. Background Worker Status */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Layers className="h-4 w-4 text-on-surface-variant" />
                Background Worker
              </span>
              <span className="px-2 py-0.5 rounded-xs font-mono text-[11px] font-semibold bg-surface-dim border border-outline text-on-surface-variant">
                {healthData?.worker.status === "running"
                  ? "Running"
                  : healthData?.worker.status === "stopped"
                  ? "Stopped"
                  : "Not Configured"}
              </span>
            </div>
            <div className="font-mono text-label-sm text-on-surface font-semibold">
              {healthData?.worker.status === "not_configured"
                ? "Not Configured"
                : healthData?.worker.status || "Unknown"}
            </div>
            <div
              className="font-label text-[11px] text-on-surface-variant mt-1 truncate"
              title={healthData?.worker.details || "No worker daemon configured in runtime"}
            >
              {healthData?.worker.details || "No worker daemon configured in runtime"}
            </div>
          </div>

          {/* 5. Worker Queue Latency */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Activity className="h-4 w-4 text-on-surface-variant" />
                Worker Queue Latency
              </span>
              <span className="px-2 py-0.5 rounded-xs font-mono text-[11px] font-semibold bg-surface-dim border border-outline text-on-surface-variant">
                {healthData?.queue.latency_ms != null ? `${healthData.queue.latency_ms} ms` : "N/A"}
              </span>
            </div>
            <div className="font-mono text-label-sm text-on-surface font-semibold">
              {healthData?.queue.latency_ms != null ? `${healthData.queue.latency_ms} ms` : "Not Configured"}
            </div>
            <div
              className="font-label text-[11px] text-on-surface-variant mt-1 truncate"
              title={healthData?.queue.details || "No message queue configured"}
            >
              {healthData?.queue.details || "No message queue configured"}
            </div>
          </div>

          {/* 6. Last Health Check Timestamp */}
          <div className="p-3.5 bg-surface-container border border-outline rounded-xs flex flex-col justify-between">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label text-label-xs text-on-surface-variant uppercase flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-primary" />
                Last Health Check
              </span>
              <span className="px-2 py-0.5 rounded-xs font-mono text-[11px] font-semibold bg-surface-dim border border-outline text-on-surface-variant">
                UTC
              </span>
            </div>
            <div className="font-mono text-label-xs text-on-surface font-semibold truncate">
              {formatUTC(healthData?.timestamp || healthLastChecked)}
            </div>
            <div className="font-label text-[11px] text-on-surface-variant mt-1">
              Standard: ISO 8601 UTC
            </div>
          </div>
        </div>
      </div>

      {/* ========================================================================= */}
      {/* MAIN GRID: TENANTS TABLE AND PROVISION FORM                                */}
      {/* ========================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
        {/* Tenants List */}
        <div className="lg:col-span-2 bg-surface-container-low border border-outline rounded-xs p-5">
          <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
            <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
              MANAGED ORGANIZATIONS (TENANTS)
            </h2>
            <span className="font-mono text-label-xs text-on-surface-variant">
              COUNT: {tenants.length}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left font-body text-body-sm">
              <thead className="border-b border-outline-variant font-label text-label-xs text-on-surface-variant uppercase">
                <tr>
                  <th className="pb-2">Tenant ID</th>
                  <th className="pb-2">Organization Name</th>
                  <th className="pb-2">Slug</th>
                  <th className="pb-2">Tier</th>
                  <th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant font-mono text-label-sm">
                {tenants.map((t) => (
                  <tr key={t.tenant_id} className="hover:bg-surface-container">
                    <td className="py-2.5 text-primary font-semibold">{t.tenant_id}</td>
                    <td className="py-2.5 font-body text-on-surface">{t.name}</td>
                    <td className="py-2.5 text-on-surface-variant">{t.slug}</td>
                    <td className="py-2.5 uppercase text-label-xs">{t.tier}</td>
                    <td className="py-2.5">
                      <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary-container text-on-primary-container">
                        {t.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Provision New Organization Form */}
        <div className="bg-surface-container-low border border-outline rounded-xs p-5">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface border-b border-outline-variant pb-3 mb-4">
            PROVISION NEW TENANT
          </h2>
          <form onSubmit={handleCreateTenant} className="space-y-4 font-label text-label-sm">
            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Organization Name
              </label>
              <input
                type="text"
                required
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                placeholder="Acme Financial Corp"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Slug (URL-Safe)
              </label>
              <input
                type="text"
                required
                value={newOrgSlug}
                onChange={(e) => setNewOrgSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))}
                placeholder="acme-corp"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface font-mono placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Subscription Tier
              </label>
              <select
                value={newOrgTier}
                onChange={(e) => setNewOrgTier(e.target.value)}
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="standard">Standard</option>
                <option value="enterprise">Enterprise</option>
              </select>
            </div>

            <button
              type="submit"
              className="w-full py-2 bg-primary text-on-primary font-semibold rounded-xs hover:bg-primary/90 flex items-center justify-center gap-1.5 transition-colors"
            >
              <Plus className="h-4 w-4" />
              <span>Provision Organization</span>
            </button>
          </form>
        </div>
      </div>

      {/* Global Users Table */}
      <div className="bg-surface-container-low border border-outline rounded-xs p-5">
        <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
            GLOBAL USER IDENTITIES & RBAC ROLES
          </h2>
          <span className="font-mono text-label-xs text-on-surface-variant">
            COUNT: {users.length}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-body text-body-sm">
            <thead className="border-b border-outline-variant font-label text-label-xs text-on-surface-variant uppercase">
              <tr>
                <th className="pb-2">User ID</th>
                <th className="pb-2">Email</th>
                <th className="pb-2">Full Name</th>
                <th className="pb-2">Assigned Role</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant font-mono text-label-sm">
              {users.map((u) => (
                <tr key={u.user_id} className="hover:bg-surface-container">
                  <td className="py-2.5 text-primary">{u.user_id}</td>
                  <td className="py-2.5 font-body text-on-surface">{u.email}</td>
                  <td className="py-2.5 font-body text-on-surface-variant">{u.full_name}</td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded-xs text-[11px] bg-secondary-container text-on-secondary-container font-semibold">
                      {u.role}
                    </span>
                  </td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary-container text-on-primary-container">
                      {u.is_active ? "ACTIVE" : "INACTIVE"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
