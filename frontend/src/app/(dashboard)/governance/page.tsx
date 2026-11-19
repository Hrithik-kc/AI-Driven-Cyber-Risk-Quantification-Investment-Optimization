"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  FileCheck2,
  Shield,
  AlertTriangle,
  FileQuestion,
  RefreshCw,
  Search,
  Filter,
  CheckCircle,
  Clock,
  Layers,
  Info,
} from "lucide-react";
import {
  getGovernanceSummary,
  getGovernanceGaps,
  listFrameworkMappings,
  FrameworkMappingItem,
  GovernanceSummaryResponse,
  GovernanceGapsResponse,
} from "@/lib/api/governance";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { StateView } from "@/components/status/StateView";
import { formatPercent } from "@/lib/format";

export default function GovernancePage() {
  const [summary, setSummary] = useState<GovernanceSummaryResponse | null>(null);
  const [gaps, setGaps] = useState<GovernanceGapsResponse | null>(null);
  const [mappings, setMappings] = useState<FrameworkMappingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [functionFilter, setFunctionFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");

  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, gapsRes, mapRes] = await Promise.all([
        getGovernanceSummary(),
        getGovernanceGaps(),
        listFrameworkMappings({
          function_id: functionFilter !== "all" ? functionFilter : undefined,
          review_status: statusFilter !== "all" ? statusFilter : undefined,
        }),
      ]);
      setSummary(sumRes);
      setGaps(gapsRes);
      setMappings(mapRes.mappings || []);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load governance framework data";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [functionFilter, statusFilter]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const filteredMappings = useMemo(() => {
    if (!search.trim()) return mappings;
    const term = search.toLowerCase();
    return mappings.filter(
      (m) =>
        m.framework_control_or_outcome.toLowerCase().includes(term) ||
        m.control_id.toLowerCase().includes(term) ||
        (m.mapping_rationale && m.mapping_rationale.toLowerCase().includes(term))
    );
  }, [mappings, search]);

  const columns: Column<FrameworkMappingItem>[] = [
    {
      key: "framework_control_or_outcome",
      header: "NIST CSF 2.0 Outcome",
      sortable: true,
      render: (row) => (
        <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400 text-xs">
          {row.framework_control_or_outcome}
        </span>
      ),
    },
    {
      key: "control_id",
      header: "Mapped Control",
      sortable: true,
      render: (row) => (
        <span className="font-mono text-slate-800 dark:text-slate-200 text-xs font-semibold">
          {row.control_id}
        </span>
      ),
    },
    {
      key: "mapping_rationale",
      header: "Rationale & Evidence",
      render: (row) => (
        <div>
          <div className="text-xs text-slate-700 dark:text-slate-300 font-medium">
            {row.mapping_rationale || "No rationale provided"}
          </div>
          {row.evidence_ref && (
            <div className="text-[11px] text-slate-400 font-mono mt-0.5">
              Ref: {row.evidence_ref}
            </div>
          )}
        </div>
      ),
    },
    {
      key: "review_status",
      header: "Review Status",
      sortable: true,
      render: (row) => {
        const s = row.review_status?.toLowerCase();
        const colors =
          s === "mapped"
            ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-400"
            : s === "evidence_missing"
            ? "bg-amber-100 dark:bg-amber-950 text-amber-700 dark:text-amber-400"
            : "bg-rose-100 dark:bg-rose-950 text-rose-700 dark:text-rose-400";
        return (
          <span className={`inline-flex px-2 py-0.5 rounded text-[10px] font-bold ${colors}`}>
            {row.review_status}
          </span>
        );
      },
    },
    {
      key: "implementation_status",
      header: "Implementation",
      sortable: true,
      render: (row) => (
        <span className="text-xs text-slate-600 dark:text-slate-400 capitalize">
          {row.implementation_status?.replace(/_/g, " ")}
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
            NIST CSF 2.0 Governance & Compliance Mapping
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Traceability of security controls, evidence, and coverage gaps to NIST Cybersecurity Framework 2.0 (FR-31).
          </p>
        </div>
        <button
          onClick={fetchData}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 shadow-2xs transition-colors"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {loading ? (
        <StateView state="loading" message="Loading NIST CSF 2.0 governance mappings..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchData} />
      ) : (
        <>
          {/* Top Metrics Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard
              title="Overall Coverage"
              value={formatPercent(summary?.coverage_percentage || 0, 1)}
              subtitle="NIST CSF 2.0 outcomes mapped"
              dataLabel="observed"
            />
            <MetricCard
              title="Total Mappings"
              value={String(summary?.total_mappings || mappings.length)}
              subtitle="Active control associations"
              dataLabel="observed"
            />
            <MetricCard
              title="Identified Gaps"
              value={String(gaps?.total_gaps || 0)}
              subtitle="Unaddressed outcomes or controls"
              dataLabel="observed"
            />
            <MetricCard
              title="Missing Evidence"
              value={String(gaps?.missing_evidence_count || 0)}
              subtitle="Pending audit documentation"
              dataLabel="observed"
            />
          </div>

          {/* Function Progress Bars */}
          {summary?.function_coverage && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
                NIST CSF 2.0 Function Coverage
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {Object.entries(summary.function_coverage).map(([fnKey, covPct]) => {
                  const names: Record<string, string> = {
                    GV: "Govern (GV)",
                    ID: "Identify (ID)",
                    PR: "Protect (PR)",
                    DE: "Detect (DE)",
                    RS: "Respond (RS)",
                    RC: "Recover (RC)",
                  };
                  return (
                    <div key={fnKey} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                      <div className="flex items-center justify-between text-xs mb-1.5 font-semibold text-slate-700 dark:text-slate-300">
                        <span>{names[fnKey] || fnKey}</span>
                        <span>{formatPercent(covPct, 0)}</span>
                      </div>
                      <div className="w-full bg-slate-200 dark:bg-slate-800 rounded-full h-2 overflow-hidden">
                        <div
                          className="bg-indigo-600 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${Math.min(100, Math.max(5, covPct))}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Search & Filter */}
          <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between p-4 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search outcomes (e.g. PR.AA-01), controls, rationale..."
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
                value={functionFilter}
                onChange={(e) => setFunctionFilter(e.target.value)}
                className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
              >
                <option value="all">All Functions</option>
                <option value="GV">Govern (GV)</option>
                <option value="ID">Identify (ID)</option>
                <option value="PR">Protect (PR)</option>
                <option value="DE">Detect (DE)</option>
                <option value="RS">Respond (RS)</option>
                <option value="RC">Recover (RC)</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
              >
                <option value="all">Review Status (All)</option>
                <option value="mapped">Mapped</option>
                <option value="evidence_missing">Evidence Missing</option>
                <option value="unmapped">Unmapped</option>
                <option value="review_required">Review Required</option>
              </select>
            </div>
          </div>

          {/* Mappings Table */}
          {filteredMappings.length === 0 ? (
            <StateView
              state="empty"
              title="No framework mappings match"
              message="Adjust filters or upload framework mappings via Data Sources."
            />
          ) : (
            <DataTable
              data={filteredMappings}
              columns={columns}
              keyExtractor={(row) => row.mapping_id || `${row.framework_control_or_outcome}-${row.control_id}`}
              pageSize={10}
              caption="NIST CSF 2.0 framework mapping register"
            />
          )}

          {/* Regulatory Disclaimer */}
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-start gap-3">
            <Info className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" />
            <div className="text-xs text-slate-600 dark:text-slate-400">
              <span className="font-semibold text-slate-900 dark:text-slate-200 block mb-0.5">
                Governance Boundary Notice
              </span>
              Framework mappings represent reviewable decision-support alignments and do not certify formal regulatory compliance or third-party audit clearance without verified independent validation.
            </div>
          </div>
        </>
      )}
    </div>
  );
}
