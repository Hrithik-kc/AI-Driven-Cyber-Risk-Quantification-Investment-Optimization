"use client";

import React, { useEffect, useState, useMemo } from "react";
import {
  RefreshCw,
  Search,
  Info,
  ShieldCheck,
  AlertTriangle,
  ExternalLink,
} from "lucide-react";
import {
  getGovernanceSummary,
  getGovernanceGaps,
  listFrameworkMappings,
  syncFramework,
  FrameworkMappingItem,
  GovernanceGapsResponse,
} from "@/lib/api/governance";
import { StateView } from "@/components/status/StateView";
import { formatPercent } from "@/lib/format";

interface NISTFunctionOverview {
  name: string;
  coverage_pct: number;
  covered_outcomes: number;
  total_outcomes: number;
}

interface GovernanceSummaryData {
  framework_id?: string;
  name?: string;
  overall_coverage_pct?: number;
  total_active_mappings?: number;
  total_gaps_identified?: number;
  unmapped_controls_count?: number;
  missing_evidence_count?: number;
  functions_overview?: Record<string, NISTFunctionOverview>;
  critical_and_high_gaps?: Array<{
    gap_id: string;
    function_id: string;
    function_name: string;
    category_id: string;
    category_name: string;
    gap_type: string;
    severity: string;
    total_outcomes: number;
    covered_outcomes: number;
    rationale: string;
    recommended_action: string;
  }>;
  unmapped_controls?: Array<{
    control_id: string;
    control_name: string;
    cost: number;
    effectiveness: number;
    status: string;
    recommendation: string;
  }>;
  disclaimer?: string;
}

function getAsciiBar(pct: number): string {
  const clamped = Math.max(0, Math.min(100, pct));
  const filled = Math.round((clamped / 100) * 10);
  return `[${"█".repeat(filled)}${"░".repeat(10 - filled)}]`;
}

export default function GovernancePage() {
  const [summary, setSummary] = useState<GovernanceSummaryData | null>(null);
  const [, setGaps] = useState<GovernanceGapsResponse | null>(null);
  const [mappings, setMappings] = useState<FrameworkMappingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [functionFilter, setFunctionFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        let [sumRes, gapsRes, mapRes] = await Promise.all([
          getGovernanceSummary() as Promise<GovernanceSummaryData>,
          getGovernanceGaps(),
          listFrameworkMappings({
            function_id: functionFilter !== "all" ? functionFilter : undefined,
            review_status: statusFilter !== "all" ? statusFilter : undefined,
          }),
        ]);

        // Auto-synchronize standard framework mappings if current tenant has 0 mappings
        if ((!mapRes.mappings || mapRes.mappings.length === 0) && (!sumRes.total_active_mappings || sumRes.total_active_mappings === 0)) {
          try {
            await syncFramework();
            [sumRes, gapsRes, mapRes] = await Promise.all([
              getGovernanceSummary() as Promise<GovernanceSummaryData>,
              getGovernanceGaps(),
              listFrameworkMappings({
                function_id: functionFilter !== "all" ? functionFilter : undefined,
                review_status: statusFilter !== "all" ? statusFilter : undefined,
              }),
            ]);
          } catch {
            // Non-blocking fallback if sync endpoint fails
          }
        }

        if (!ignore) {
          setSummary(sumRes);
          setGaps(gapsRes);
          setMappings(mapRes.mappings || []);
          setError(null);
          setLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load governance framework data";
          setError(msg);
          setLoading(false);
        }
      }
    }
    void init();
    return () => {
      ignore = true;
    };
  }, [functionFilter, statusFilter]);

  const handleRefresh = async () => {
    setLoading(true);
    try {
      await syncFramework();
      const [sumRes, gapsRes, mapRes] = await Promise.all([
        getGovernanceSummary() as Promise<GovernanceSummaryData>,
        getGovernanceGaps(),
        listFrameworkMappings({
          function_id: functionFilter !== "all" ? functionFilter : undefined,
          review_status: statusFilter !== "all" ? statusFilter : undefined,
        }),
      ]);
      setSummary(sumRes);
      setGaps(gapsRes);
      setMappings(mapRes.mappings || []);
      setError(null);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load governance framework data";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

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

  const functionsList = useMemo(() => {
    const defaultFns: Record<string, { code: string; label: string }> = {
      GV: { code: "GV", label: "GV · GOVERN" },
      ID: { code: "ID", label: "ID · IDENTIFY" },
      PR: { code: "PR", label: "PR · PROTECT" },
      DE: { code: "DE", label: "DE · DETECT" },
      RS: { code: "RS", label: "RS · RESPOND" },
      RC: { code: "RC", label: "RC · RECOVER" },
    };

    return Object.entries(defaultFns).map(([key, meta]) => {
      const fnData = summary?.functions_overview?.[key];
      const covPct = fnData ? fnData.coverage_pct : 0;
      let colorClass = "text-error";
      if (covPct >= 70) colorClass = "text-primary";
      else if (covPct >= 50) colorClass = "text-warning";

      return {
        key,
        label: meta.label,
        coveragePct: covPct,
        colorClass,
        coveredOutcomes: fnData?.covered_outcomes ?? 0,
        totalOutcomes: fnData?.total_outcomes ?? 0,
      };
    });
  }, [summary]);

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Refresh */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            NIST CSF 2.0 Governance Mapping
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Traceability of internal controls, implementation evidence, and coverage shortfalls against NIST Cybersecurity Framework 2.0.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRefresh}
          disabled={loading}
          className="inline-flex items-center gap-gutter-sm px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline hover:border-primary text-on-surface font-label text-label-sm transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-primary ${loading ? "animate-spin" : ""}`} />
          <span>$ sync framework</span>
        </button>
      </div>

      {/* Non-certification Banner */}
      <div className="bg-warning-container/30 border border-warning rounded-sm px-gutter-lg py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex items-center gap-gutter-sm font-label text-label-sm text-on-warning-container">
          <AlertTriangle className="h-4 w-4 text-warning shrink-0" aria-hidden="true" />
          <span>
            Mapping is not a compliance certification. Coverage scores reflect internal control-to-NIST CSF 2.0 alignment only.
          </span>
        </div>
        <span className="font-label text-label-sm text-warning font-bold border border-warning/50 px-gutter-sm py-0.5 rounded-xs">
          NIST CSF 2.0
        </span>
      </div>

      {loading ? (
        <StateView state="loading" message="Querying NIST CSF 2.0 governance metrics and framework mappings..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={handleRefresh} />
      ) : (
        <>
          {/* 6 NIST CSF 2.0 Function Coverage Bars */}
          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-gutter-md font-label text-label-sm tabular-nums">
            {functionsList.map((fn) => (
              <div
                key={fn.key}
                className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col justify-between"
              >
                <div className="text-on-surface-variant font-medium text-label-xs">{fn.label}</div>
                <div className={`font-headline text-headline-md mt-gutter-xs ${fn.colorClass}`}>
                  {formatPercent(fn.coveragePct, 0)}
                </div>
                <div className="text-on-surface-variant mt-gutter-xs font-mono text-[11px]">
                  {getAsciiBar(fn.coveragePct)}
                </div>
                <div className="text-[10px] text-on-surface-variant/70 mt-gutter-xs">
                  {fn.coveredOutcomes}/{fn.totalOutcomes} outcomes
                </div>
              </div>
            ))}
          </section>

          {/* Category Mapping Table + Gap List (2/3 + 1/3) */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg items-start">
            {/* Left 2/3: NIST CSF 2.0 Category Register */}
            <section className="lg:col-span-2 bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col">
              <div className="p-gutter-md border-b border-outline flex flex-wrap items-center justify-between gap-gutter-md">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">
                    NIST CSF 2.0 Category Mapping Register
                  </h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    {mappings.length > 0
                      ? `${filteredMappings.length} of ${mappings.length} control outcomes mapped`
                      : "0 active control mappings recorded in the current dataset"}
                  </p>
                </div>

                {/* Filters */}
                <div className="flex flex-wrap items-center gap-gutter-sm">
                  <div className="relative">
                    <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-on-surface-variant" />
                    <input
                      type="text"
                      placeholder="Filter outcome..."
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="pl-8 pr-2.5 py-1 text-label-sm rounded-xs bg-surface-dim border border-outline text-on-surface placeholder-on-surface-variant/60 focus:outline-hidden focus:border-primary w-40"
                    />
                  </div>

                  <select
                    value={functionFilter}
                    onChange={(e) => setFunctionFilter(e.target.value)}
                    className="px-2 py-1 text-label-sm rounded-xs bg-surface-dim border border-outline text-on-surface focus:outline-hidden focus:border-primary"
                  >
                    <option value="all">All Functions</option>
                    <option value="GV">GV · Govern</option>
                    <option value="ID">ID · Identify</option>
                    <option value="PR">PR · Protect</option>
                    <option value="DE">DE · Detect</option>
                    <option value="RS">RS · Respond</option>
                    <option value="RC">RC · Recover</option>
                  </select>

                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="px-2 py-1 text-label-sm rounded-xs bg-surface-dim border border-outline text-on-surface focus:outline-hidden focus:border-primary"
                  >
                    <option value="all">Status (All)</option>
                    <option value="mapped">Mapped</option>
                    <option value="evidence_missing">Evidence Missing</option>
                    <option value="unmapped">Unmapped</option>
                    <option value="review_required">Review Required</option>
                  </select>
                </div>
              </div>

              {filteredMappings.length === 0 ? (
                <div className="p-gutter-xl text-center flex flex-col items-center justify-center gap-gutter-sm font-label text-label-sm">
                  <ShieldCheck className="h-8 w-8 text-on-surface-variant/40" />
                  <p className="text-on-surface font-semibold">No control mappings found</p>
                  <p className="text-on-surface-variant max-w-md">
                    Controls can be mapped to NIST CSF 2.0 categories via the Data Sources ingestion pipeline or security controls register.
                  </p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse font-label text-label-sm">
                    <thead className="bg-surface-container border-b border-outline text-on-surface-variant uppercase text-label-xs">
                      <tr>
                        <th className="px-gutter-md py-gutter-sm">Outcome</th>
                        <th className="px-gutter-md py-gutter-sm">Mapped Control</th>
                        <th className="px-gutter-md py-gutter-sm">State</th>
                        <th className="px-gutter-md py-gutter-sm">Implementation</th>
                        <th className="px-gutter-md py-gutter-sm">Rationale &amp; Evidence</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline-variant tabular-nums">
                      {filteredMappings.map((row) => {
                        const s = row.review_status?.toLowerCase();
                        let badgeStyle = "bg-surface-container text-on-surface-variant border-outline";
                        if (s === "mapped") {
                          badgeStyle = "bg-primary-container text-on-primary-container border-primary";
                        } else if (s === "evidence_missing") {
                          badgeStyle = "bg-warning-container text-on-warning-container border-warning";
                        } else if (s === "unmapped" || s === "review_required") {
                          badgeStyle = "bg-error-container text-on-error-container border-error";
                        }

                        return (
                          <tr key={row.mapping_id || `${row.framework_control_or_outcome}-${row.control_id}`} className="hover:bg-surface-container/50">
                            <td className="px-gutter-md py-gutter-md text-primary font-bold">
                              {row.framework_control_or_outcome}
                            </td>
                            <td className="px-gutter-md py-gutter-md text-on-surface font-semibold">
                              {row.control_id}
                            </td>
                            <td className="px-gutter-md py-gutter-md">
                              <span className={`px-gutter-xs py-0.5 rounded-xs border text-[10px] uppercase font-bold ${badgeStyle}`}>
                                {row.review_status}
                              </span>
                            </td>
                            <td className="px-gutter-md py-gutter-md text-on-surface-variant capitalize">
                              {row.implementation_status?.replace(/_/g, " ")}
                            </td>
                            <td className="px-gutter-md py-gutter-md text-on-surface-variant text-body-sm">
                              <div>{row.mapping_rationale || "—"}</div>
                              {row.evidence_ref && (
                                <div className="text-[10px] text-secondary font-mono mt-0.5">
                                  Ref: {row.evidence_ref}
                                </div>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {/* Right 1/3: High-Risk Gaps & Unmapped Controls */}
            <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="border-b border-outline-variant pb-gutter-sm flex items-center justify-between">
                <h2 className="font-title text-title-md text-on-surface">Coverage Gaps &amp; Shortfalls</h2>
                <span className="font-label text-label-xs px-gutter-xs py-0.5 rounded-xs bg-error-container text-on-error-container border border-error">
                  {summary?.total_gaps_identified ?? summary?.critical_and_high_gaps?.length ?? 0} GAPS
                </span>
              </div>

              {/* Unmapped Controls */}
              {summary?.unmapped_controls && summary.unmapped_controls.length > 0 && (
                <div className="flex flex-col gap-gutter-xs">
                  <span className="font-label text-label-xs text-on-surface-variant uppercase font-semibold">
                    Unmapped Security Controls ({summary.unmapped_controls.length})
                  </span>
                  <div className="space-y-gutter-xs max-h-60 overflow-y-auto pr-1">
                    {summary.unmapped_controls.map((ctrl) => (
                      <div
                        key={ctrl.control_id}
                        className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-sm font-label text-label-sm"
                      >
                        <div className="flex items-center justify-between text-on-surface font-semibold">
                          <span>{ctrl.control_name}</span>
                          <span className="text-warning text-label-xs border border-warning/40 px-1 py-0.2 rounded-xs">
                            UNMAPPED
                          </span>
                        </div>
                        <div className="text-on-surface-variant text-[11px] mt-gutter-xs">
                          {ctrl.recommendation}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Critical & High Gaps */}
              <div className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-xs text-on-surface-variant uppercase font-semibold">
                  NIST CSF 2.0 Critical &amp; High Gaps
                </span>
                {summary?.critical_and_high_gaps && summary.critical_and_high_gaps.length > 0 ? (
                  <div className="space-y-gutter-xs max-h-80 overflow-y-auto pr-1">
                    {summary.critical_and_high_gaps.map((gap) => {
                      const isCritical = gap.severity === "Critical";
                      return (
                        <div
                          key={gap.gap_id}
                          className={`bg-surface-dim border rounded-xs p-gutter-sm font-label text-label-sm ${
                            isCritical ? "border-error/80" : "border-warning/70"
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <span className={isCritical ? "text-error font-bold" : "text-warning font-bold"}>
                              {gap.category_id} · {gap.category_name}
                            </span>
                            <span
                              className={`text-[10px] px-1 py-0.2 rounded-xs uppercase font-bold ${
                                isCritical
                                  ? "bg-error-container text-on-error-container"
                                  : "bg-warning-container text-on-warning-container"
                              }`}
                            >
                              {gap.severity}
                            </span>
                          </div>
                          <p className="text-on-surface-variant text-[11px] mt-gutter-xs">
                            {gap.rationale}
                          </p>
                          <div className="text-secondary text-[11px] mt-gutter-xs flex items-center gap-1">
                            <ExternalLink className="h-3 w-3 shrink-0" />
                            <span>{gap.recommended_action}</span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="font-label text-label-sm text-on-surface-variant">
                    No critical or high severity gaps identified.
                  </p>
                )}
              </div>
            </section>
          </div>

          {/* Regulatory Disclaimer Notice */}
          <div className="p-gutter-md rounded-sm bg-surface-container-low border border-outline flex items-start gap-gutter-sm font-label text-label-sm">
            <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
            <div className="text-on-surface-variant space-y-0.5">
              <span className="font-bold text-on-surface block">Governance Boundary Notice (PRD FR-31)</span>
              <p>
                {summary?.disclaimer ||
                  "Framework mappings represent reviewable decision-support alignments and do not certify formal regulatory compliance or third-party audit clearance without verified independent validation."}
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
