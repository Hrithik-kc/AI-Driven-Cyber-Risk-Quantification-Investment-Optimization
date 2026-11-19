"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  ShieldAlert,
  Flame,
  Search,
  Filter,
  RefreshCw,
  ExternalLink,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";
import {
  listVulnerabilities,
  VulnerabilityRecordItem,
} from "@/lib/api/vulnerabilities";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { formatDate } from "@/lib/format";

export default function VulnerabilitiesPage() {
  const [vulns, setVulns] = useState<VulnerabilityRecordItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [kevFilter, setKevFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");

  const fetchVulns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listVulnerabilities({
        page: 1,
        page_size: 100,
        known_exploited: kevFilter === "all" ? undefined : kevFilter === "yes",
        status: statusFilter !== "all" ? statusFilter : undefined,
        severity: severityFilter !== "all" ? severityFilter : undefined,
      });
      setVulns(res.vulnerabilities || []);
      setTotalCount(res.total || res.vulnerabilities?.length || 0);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load vulnerability findings";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [kevFilter, statusFilter, severityFilter]);

  useEffect(() => {
    fetchVulns();
  }, [fetchVulns]);

  const filteredVulns = useMemo(() => {
    if (!search.trim()) return vulns;
    const term = search.toLowerCase();
    return vulns.filter(
      (v) =>
        v.cve_id.toLowerCase().includes(term) ||
        v.asset_id.toLowerCase().includes(term) ||
        (v.source && v.source.toLowerCase().includes(term))
    );
  }, [vulns, search]);

  const kevCount = useMemo(() => {
    return vulns.filter((v) => v.known_exploited).length;
  }, [vulns]);

  const criticalCount = useMemo(() => {
    return vulns.filter((v) => (v.cvss_score || 0) >= 9.0).length;
  }, [vulns]);

  const openCount = useMemo(() => {
    return vulns.filter((v) => v.status === "open").length;
  }, [vulns]);

  const columns: Column<VulnerabilityRecordItem>[] = [
    {
      key: "cve_id",
      header: "CVE ID",
      sortable: true,
      render: (row) => (
        <a
          href={`https://nvd.nist.gov/vuln/detail/${encodeURIComponent(row.cve_id)}`}
          target="_blank"
          rel="noopener noreferrer"
          className="font-mono font-semibold text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
        >
          {row.cve_id}
          <ExternalLink className="h-3 w-3 opacity-60" />
        </a>
      ),
    },
    {
      key: "asset_id",
      header: "Affected Asset",
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-slate-800 dark:text-slate-200">
          {row.asset_id}
        </span>
      ),
    },
    {
      key: "cvss_score",
      header: "CVSS v3",
      sortable: true,
      align: "center",
      render: (row) => {
        const score = row.cvss_score ?? 0;
        const color =
          score >= 9.0
            ? "bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-400 border-rose-200 dark:border-rose-900"
            : score >= 7.0
            ? "bg-amber-100 dark:bg-amber-950/70 text-amber-700 dark:text-amber-400 border-amber-200 dark:border-amber-900"
            : score >= 4.0
            ? "bg-blue-100 dark:bg-blue-950/70 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-900"
            : "bg-emerald-100 dark:bg-emerald-950/70 text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-900";
        return (
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-mono font-bold border ${color}`}>
            {row.cvss_score !== null ? row.cvss_score.toFixed(1) : "N/A"}
          </span>
        );
      },
    },
    {
      key: "known_exploited",
      header: "CISA KEV",
      sortable: true,
      align: "center",
      render: (row) =>
        row.known_exploited ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-900">
            <Flame className="h-3 w-3" /> Exploited
          </span>
        ) : (
          <span className="text-[11px] text-slate-400 dark:text-slate-500">No</span>
        ),
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (row) => {
        const isResolved = row.status === "resolved";
        const isInProgress = row.status === "in_progress";
        const badgeColor = isResolved
          ? "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-900"
          : isInProgress
          ? "bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-400 border-amber-200 dark:border-amber-900"
          : "bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-400 border-rose-200 dark:border-rose-900";
        return (
          <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium border ${badgeColor}`}>
            {row.status}
          </span>
        );
      },
    },
    {
      key: "source",
      header: "Scanner / Source",
      render: (row) => (
        <span className="text-xs text-slate-600 dark:text-slate-400">
          {row.source || "Manual"}
        </span>
      ),
    },
    {
      key: "data_label",
      header: "Provenance",
      render: (row) => <DataLabelBadge label={row.data_label} />,
    },
    {
      key: "source_date",
      header: "Reported",
      render: (row) => (
        <span className="text-xs text-slate-500 dark:text-slate-400">
          {formatDate(row.source_date)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Vulnerability Findings
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Correlated CVEs, CVSS severity, CISA KEV exploitation signals, and affected systems (FR-05).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => fetchVulns()}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 shadow-2xs transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Metrics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Findings"
          value={String(totalCount)}
          subtitle="Identified across infrastructure"
          dataLabel="observed"
        />
        <MetricCard
          title="Known Exploited (KEV)"
          value={String(kevCount)}
          subtitle="Active in-the-wild threats"
          dataLabel="observed"
        />
        <MetricCard
          title="Critical Severity (9.0+)"
          value={String(criticalCount)}
          subtitle="Severe systemic risk"
          dataLabel="observed"
        />
        <MetricCard
          title="Unresolved (Open)"
          value={String(openCount)}
          subtitle="Pending remediation action"
          dataLabel="observed"
        />
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between p-4 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search by CVE-ID, asset ID, or scanner..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-hidden focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Filter className="h-3.5 w-3.5" />
            <span>Filters:</span>
          </div>

          <select
            value={kevFilter}
            onChange={(e) => setKevFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">KEV Status (All)</option>
            <option value="yes">Known Exploited Only</option>
            <option value="no">Not in KEV</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">All Statuses</option>
            <option value="open">Open</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
          </select>

          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical (9.0 - 10.0)</option>
            <option value="high">High (7.0 - 8.9)</option>
            <option value="medium">Medium (4.0 - 6.9)</option>
            <option value="low">Low (0.1 - 3.9)</option>
          </select>
        </div>
      </div>

      {/* Main Table */}
      {loading ? (
        <StateView state="loading" message="Loading vulnerability registry findings..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchVulns} />
      ) : filteredVulns.length === 0 ? (
        <StateView
          state="empty"
          title="No vulnerability findings match criteria"
          message="Try loosening filter criteria or import fresh scan data via Data Sources."
        />
      ) : (
        <DataTable
          data={filteredVulns}
          columns={columns}
          keyExtractor={(row) => `${row.cve_id}-${row.asset_id}`}
          pageSize={10}
          caption="Vulnerabilities and security findings list"
        />
      )}
    </div>
  );
}
