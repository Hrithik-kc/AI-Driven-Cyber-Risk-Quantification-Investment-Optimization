"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  ShieldAlert,
  Server,
  Layers,
  Activity,
  Database,
  RefreshCw,
  Flame,
  AlertTriangle,
} from "lucide-react";
import {
  getOverviewDashboard,
  getExecutiveDashboard,
  getTechnicalDashboard,
} from "@/lib/api/dashboard";
import {
  ExecutiveDashboardResponse,
  OverviewDashboardResponse,
  TechnicalDashboardResponse,
  TopExposureItem,
  PriorityFinding,
} from "@/lib/types/api";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { DataTable, Column } from "@/components/tables/DataTable";
import { formatINR, formatPercent, formatDate } from "@/lib/format";

type ViewMode = "executive" | "technical";

export default function OverviewPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("executive");

  // API Data States
  const [overviewData, setOverviewData] = useState<OverviewDashboardResponse | null>(null);
  const [executiveData, setExecutiveData] = useState<ExecutiveDashboardResponse | null>(null);
  const [technicalData, setTechnicalData] = useState<TechnicalDashboardResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const assessmentTimestamp = executiveData?.assessment_timestamp || overviewData?.timestamp;
  const assessmentAgeInfo = React.useMemo(() => {
    if (!assessmentTimestamp) return null;
    const assessed = new Date(assessmentTimestamp);
    const now = new Date();
    const diffMs = now.getTime() - assessed.getTime();
    const hours = Math.floor(diffMs / (1000 * 60 * 60));
    const days = Math.floor(hours / 24);

    let ageString = "";
    if (hours < 1) {
      const mins = Math.max(1, Math.floor(diffMs / (1000 * 60)));
      ageString = `${mins}m ago`;
    } else if (hours < 24) {
      ageString = `${hours}h ago`;
    } else {
      const remHours = hours % 24;
      ageString = `${days}d ${remHours}h ago (${hours}h total)`;
    }

    return {
      timestamp: assessmentTimestamp,
      formattedAge: ageString,
      isStale: hours >= 24,
      hours,
    };
  }, [assessmentTimestamp]);

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewRes, execRes, techRes] = await Promise.all([
        getOverviewDashboard(),
        getExecutiveDashboard(),
        getTechnicalDashboard({ page: 1, pageSize: 10 }),
      ]);

      setOverviewData(overviewRes);
      setExecutiveData(execRes);
      setTechnicalData(techRes);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load dashboard metrics";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const [overviewRes, execRes, techRes] = await Promise.all([
          getOverviewDashboard(),
          getExecutiveDashboard(),
          getTechnicalDashboard({ page: 1, pageSize: 10 }),
        ]);

        if (!ignore) {
          setOverviewData(overviewRes);
          setExecutiveData(execRes);
          setTechnicalData(techRes);
          setLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load dashboard metrics";
          setError(msg);
          setLoading(false);
        }
      }
    }

    void init();

    return () => {
      ignore = true;
    };
  }, []);

  // Top Exposures Columns
  const topExposureColumns: Column<TopExposureItem>[] = [
    {
      key: "asset_id",
      header: "Asset Identifier",
      sortable: true,
      render: (r) => (
        <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">
          {r.asset_id}
        </span>
      ),
    },
    {
      key: "criticality",
      header: "Criticality",
      sortable: true,
      render: (r) => {
        const isCritical = r.criticality.toLowerCase() === "critical";
        const isHigh = r.criticality.toLowerCase() === "high";
        return (
          <span
            className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold ${
              isCritical
                ? "bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 border border-rose-200"
                : isHigh
                ? "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200"
                : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            {r.criticality}
          </span>
        );
      },
    },
    {
      key: "internet_exposed",
      header: "Internet Facing",
      sortable: true,
      render: (r) => (
        <span
          className={`inline-flex items-center gap-1 text-[11px] font-medium ${
            r.internet_exposed ? "text-rose-600 font-semibold" : "text-slate-500"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              r.internet_exposed ? "bg-rose-500" : "bg-slate-400"
            }`}
          />
          {r.internet_exposed ? "Yes (Exposed)" : "Internal Only"}
        </span>
      ),
    },
    {
      key: "service_id",
      header: "Service",
      render: (r) => (
        <span className="text-slate-600 dark:text-slate-400 font-mono text-[11px]">
          {r.service_id || "Unassigned"}
        </span>
      ),
    },
    {
      key: "asset_value_inr",
      header: "Asset Valuation",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-mono text-slate-700 dark:text-slate-300">
          {formatINR(r.asset_value_inr)}
        </span>
      ),
    },
    {
      key: "allocated_risk_eal",
      header: "Allocated EAL / Year",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-mono font-bold text-rose-700 dark:text-rose-400">
          {formatINR(r.allocated_risk_eal)}
        </span>
      ),
    },
  ];

  // Technical Priority Findings Columns
  const priorityFindingsColumns: Column<PriorityFinding>[] = [
    {
      key: "cve_id",
      header: "CVE Identifier",
      sortable: true,
      render: (r) => (
        <span className="font-mono font-bold text-indigo-700 dark:text-indigo-400">
          {r.cve_id}
        </span>
      ),
    },
    {
      key: "asset_id",
      header: "Impacted Asset",
      sortable: true,
      render: (r) => <span className="font-mono text-slate-700">{r.asset_id}</span>,
    },
    {
      key: "cvss_score",
      header: "CVSS Base",
      sortable: true,
      render: (r) => (
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded font-mono font-bold text-xs ${
            r.cvss_score >= 9.0
              ? "bg-rose-100 text-rose-800"
              : r.cvss_score >= 7.0
              ? "bg-amber-100 text-amber-800"
              : "bg-blue-100 text-blue-800"
          }`}
        >
          {r.cvss_score.toFixed(1)}
        </span>
      ),
    },
    {
      key: "known_exploited",
      header: "CISA KEV Catalog",
      sortable: true,
      render: (r) => (
        <span
          className={`inline-flex items-center gap-1 font-semibold text-xs ${
            r.known_exploited ? "text-rose-700" : "text-slate-500"
          }`}
        >
          {r.known_exploited ? (
            <>
              <Flame className="h-3.5 w-3.5 text-rose-600" />
              <span>Exploited in Wild</span>
            </>
          ) : (
            <span>No KEV record</span>
          )}
        </span>
      ),
    },
    {
      key: "status",
      header: "Vulnerability Status",
      sortable: true,
      render: (r) => (
        <span className="capitalize text-slate-700 text-xs font-medium">
          {r.status.replace("_", " ")}
        </span>
      ),
    },
  ];

  if (loading) {
    return (
      <StateView
        state="loading"
        title="Loading quantitative risk overview..."
        message="Running Monte Carlo loss distributions and retrieving asset posture"
      />
    );
  }

  if (error) {
    return (
      <StateView
        state="error"
        title="Failed to Load Dashboard"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  // Check if assessment exists
  const hasAssessment =
    executiveData?.has_data ||
    (overviewData?.risk_quantification.latest_assessment_id !== null &&
      overviewData?.risk_quantification.latest_assessment_id !== undefined);

  if (!hasAssessment) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Cyber Risk Overview
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Financial cyber risk quantification, loss distributions, and control optimization metrics.
          </p>
        </div>

        <StateView
          state="empty"
          title="No assessment has been executed yet"
          message="To view financial exposure, Value at Risk, and optimal control portfolios, upload your assets and vulnerability data, then run an assessment."
          action={
            <Link
              href="/data-sources"
              className="inline-flex items-center gap-2 rounded-md bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-indigo-500 transition-colors"
            >
              <Database className="h-4 w-4" />
              <span>Go to Data Sources & Upload CSV</span>
            </Link>
          }
        />
      </div>
    );
  }

  const metrics = executiveData?.metrics;
  const simulationMeta = {
    confidenceLevel: "not reported by the API",
    horizon: "not reported by the API",
    simulationMethod: "not reported by the API",
    seed: "not reported by the API",
    currency: metrics?.baseline_eal.unit.replace("/year", "").trim() || "INR",
  };

  return (
    <div className="space-y-8">
      {/* Page Header & View Toggle */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Cyber Risk Overview
            </h1>
            <DataLabelBadge label="simulated" size="sm" />
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span>
              Assessment #{executiveData?.assessment_id ?? overviewData?.risk_quantification.latest_assessment_id ?? "N/A"}
            </span>
            <span>•</span>
            <span>
              Timestamp: {formatDate(assessmentAgeInfo?.timestamp)} ({assessmentAgeInfo?.formattedAge ?? "Unknown"})
            </span>
            {assessmentAgeInfo?.isStale && (
              <span className="rounded bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200 px-1.5 py-0.5 font-semibold text-[10px]">
                STALE (&gt; 24h old)
              </span>
            )}
          </div>
        </div>

        {/* View Mode Toggle */}
        <div className="flex items-center gap-3">
          <div
            role="group"
            aria-label="Dashboard perspective toggle"
            className="inline-flex rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 p-0.5 text-xs font-semibold"
          >
            <button
              type="button"
              onClick={() => setViewMode("executive")}
              className={`px-3 py-1.5 rounded-md transition-colors ${
                viewMode === "executive"
                  ? "bg-white dark:bg-slate-900 text-indigo-700 dark:text-indigo-400 shadow-2xs"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
              aria-pressed={viewMode === "executive"}
            >
              Executive View (FR-29)
            </button>
            <button
              type="button"
              onClick={() => setViewMode("technical")}
              className={`px-3 py-1.5 rounded-md transition-colors ${
                viewMode === "technical"
                  ? "bg-white dark:bg-slate-900 text-indigo-700 dark:text-indigo-400 shadow-2xs"
                  : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
              }`}
              aria-pressed={viewMode === "technical"}
            >
              Technical View (FR-30)
            </button>
          </div>

          <button
            onClick={handleRefresh}
            className="p-1.5 rounded-md border border-slate-300 dark:border-slate-700 text-slate-600 hover:bg-slate-100"
            title="Refresh metrics"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* 24-Hour Freshness Warning Alert */}
      {assessmentAgeInfo?.isStale && (
        <div
          role="alert"
          className="rounded-xl border border-amber-300 bg-amber-50/90 dark:border-amber-800 dark:bg-amber-950/40 p-4 text-xs shadow-2xs"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-1">
              <h3 className="font-bold text-amber-900 dark:text-amber-200 text-sm">
                Assessment Freshness Warning: Assessment Data Exceeds 24 Hours
              </h3>
              <p className="text-amber-800 dark:text-amber-300 leading-relaxed">
                This quantitative assessment was generated on{" "}
                <time dateTime={assessmentAgeInfo.timestamp} className="font-semibold">
                  {formatDate(assessmentAgeInfo.timestamp)}
                </time>{" "}
                (age: <span className="font-mono font-semibold">{assessmentAgeInfo.formattedAge}</span>).
                Because it exceeds the 24-hour freshness threshold, financial loss distributions (EAL, VaR, CVaR) and control recommendations may not reflect recent infrastructure, vulnerability disclosures, or remediations.
              </p>
              <div className="pt-1">
                <Link
                  href="/data-sources"
                  className="inline-flex items-center gap-1.5 font-semibold text-amber-900 dark:text-amber-100 underline hover:text-indigo-600"
                >
                  <Database className="h-3.5 w-3.5" />
                  <span>Upload fresh telemetry or review data sources</span>
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* EXECUTIVE VIEW */}
      {viewMode === "executive" && (
        <div className="space-y-8">
          {/* Key Financial Risk Metric Cards */}
          <section aria-label="Key Quantitative Risk Metrics">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {/* Baseline EAL */}
              <MetricCard
                title="Baseline Expected Annual Loss (EAL)"
                value={formatINR(metrics?.baseline_eal.value)}
                subtitle="per year"
                dataLabel="predicted"
                helpText="Model-projected annualized loss across current unmitigated enterprise vulnerabilities."
                simulationMeta={simulationMeta}
              />

              {/* Residual EAL */}
              <MetricCard
                title="Residual Expected Annual Loss"
                value={formatINR(metrics?.residual_eal?.value)}
                subtitle="per year"
                deltaText={`-${formatPercent(metrics?.risk_reduction_pct?.value)} Risk Reduction`}
                deltaType="positive"
                dataLabel="simulated"
                helpText="Projected loss exposure after applying the recommended defensive control portfolio."
                simulationMeta={simulationMeta}
              />

              {/* Annual Loss Avoided */}
              <MetricCard
                title="Annual Loss Avoided"
                value={formatINR(metrics?.estimated_loss_reduction?.value)}
                subtitle="saved / year"
                deltaText="Net Exposure Mitigated"
                deltaType="positive"
                dataLabel="simulated"
                helpText="Direct annualized loss reduction achieved by the active security controls."
                simulationMeta={simulationMeta}
              />

              {/* Value at Risk (VaR) */}
              <MetricCard
                title={metrics?.var_95?.label || "Value at Risk (VaR)"}
                value={formatINR(metrics?.var_95?.baseline)}
                subtitle={metrics?.var_95?.unit || "Loss threshold"}
                deltaText={metrics?.var_95?.residual !== undefined ? `Residual: ${formatINR(metrics?.var_95?.residual)}` : undefined}
                deltaType="positive"
                dataLabel="simulated"
                helpText="Maximum annual monetary loss expected within the modeled threshold (confidence level not reported by the API)."
                simulationMeta={simulationMeta}
              />

              {/* Conditional VaR / Expected Shortfall */}
              <MetricCard
                title={metrics?.cvar_95?.label || "Conditional VaR (CVaR / Tail)"}
                value={formatINR(metrics?.cvar_95?.baseline)}
                subtitle={metrics?.cvar_95?.unit || "Tail loss severity"}
                deltaText={metrics?.cvar_95?.residual !== undefined ? `Residual: ${formatINR(metrics?.cvar_95?.residual)}` : undefined}
                deltaType="neutral"
                dataLabel="simulated"
                helpText="Expected loss severity in catastrophic events exceeding the modeled threshold (confidence level not reported by the API)."
                simulationMeta={simulationMeta}
              />

              {/* ROSI & Security Spend */}
              <MetricCard
                title="Return on Security Investment (ROSI)"
                value={formatPercent(metrics?.rosi?.value)}
                subtitle={`Spend: ${formatINR(metrics?.security_investment?.value)}`}
                deltaText={metrics?.rosi?.is_positive ? "Positive Return" : "Cost Exceeds 1-Yr Avoidance"}
                deltaType={metrics?.rosi?.is_positive ? "positive" : "negative"}
                dataLabel="simulated"
                helpText={metrics?.rosi?.description || "Net financial efficiency of proposed defensive security budget."}
                simulationMeta={simulationMeta}
              />
            </div>
          </section>

          {/* Breakdown Section: Business Service & Criticality */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Risk by Business Service */}
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xs">
              <div className="flex items-center gap-2 border-b border-slate-100 dark:border-slate-800 pb-3 mb-4">
                <Layers className="h-5 w-5 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Risk Allocation by Business Service (FR-25)
                </h2>
              </div>
              <div className="space-y-3">
                {executiveData?.risk_by_service?.map((srv) => (
                  <div key={srv.service_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {srv.name}
                      </span>
                      <span className="font-mono text-slate-600 dark:text-slate-400">
                        {formatINR(srv.allocated_eal)} ({srv.percentage_of_total_risk}%)
                      </span>
                    </div>
                    <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div
                        className="bg-indigo-600 h-2 rounded-full"
                        style={{ width: `${Math.min(srv.percentage_of_total_risk, 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Risk by Criticality Tier */}
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xs">
              <div className="flex items-center gap-2 border-b border-slate-100 dark:border-slate-800 pb-3 mb-4">
                <Activity className="h-5 w-5 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Risk Concentration by Criticality Tier
                </h2>
              </div>
              <div className="space-y-3">
                {executiveData?.risk_by_criticality?.map((tier) => (
                  <div key={tier.criticality} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {tier.criticality} Assets ({tier.asset_count} systems)
                      </span>
                      <span className="font-mono text-slate-600 dark:text-slate-400">
                        {formatINR(tier.allocated_eal)} ({tier.percentage_of_total_risk}%)
                      </span>
                    </div>
                    <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div
                        className={`h-2 rounded-full ${
                          tier.criticality.toLowerCase() === "critical"
                            ? "bg-rose-500"
                            : tier.criticality.toLowerCase() === "high"
                            ? "bg-amber-500"
                            : "bg-indigo-500"
                        }`}
                        style={{ width: `${Math.min(tier.percentage_of_total_risk, 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Top Enterprise Exposures */}
          <section aria-label="Top Enterprise Exposures" className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-rose-600" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  Top Enterprise Exposures (FR-29)
                </h2>
              </div>
              <span className="text-xs text-slate-500">
                Ranked by allocated Expected Annual Loss
              </span>
            </div>

            <DataTable
              data={executiveData?.top_enterprise_exposures || []}
              columns={topExposureColumns}
              keyExtractor={(r) => r.asset_id}
              pageSize={5}
              caption="High exposure systems sorted by risk magnitude."
            />
          </section>
        </div>
      )}

      {/* TECHNICAL VIEW */}
      {viewMode === "technical" && (
        <div className="space-y-8">
          {/* Inventory Counters */}
          <section aria-label="Technical Inventory Counters">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">Total Systems</span>
                  <Server className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
                  {overviewData?.inventory_summary.total_assets}
                </p>
                <span className="text-[11px] text-slate-400">
                  {overviewData?.inventory_summary.critical_assets} Tier-1 Critical
                </span>
              </div>

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">Total Vulnerabilities</span>
                  <ShieldAlert className="h-4 w-4 text-amber-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
                  {overviewData?.inventory_summary.total_vulnerabilities}
                </p>
                <span className="text-[11px] text-rose-600 font-semibold">
                  {overviewData?.inventory_summary.known_exploited_vulnerabilities} in CISA KEV
                </span>
              </div>

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">Business Services</span>
                  <Layers className="h-4 w-4 text-indigo-600" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-100">
                  {overviewData?.inventory_summary.total_business_services}
                </p>
                <span className="text-[11px] text-slate-400">Critical business paths</span>
              </div>

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-2xs">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">Severity Breakdown</span>
                  <Flame className="h-4 w-4 text-rose-600" />
                </div>
                <p className="mt-2 text-base font-bold text-slate-800">
                  <span className="text-rose-600">
                    {overviewData?.inventory_summary.severity_breakdown.critical} Crit
                  </span>
                  <span className="text-slate-400"> / </span>
                  <span className="text-amber-600">
                    {overviewData?.inventory_summary.severity_breakdown.high} High
                  </span>
                </p>
                <span className="text-[11px] text-slate-400">CVSS v3 severity scale</span>
              </div>
            </div>
          </section>

          {/* Priority Findings Table */}
          <section aria-label="Priority Technical Findings" className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-rose-600" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  Prioritized Vulnerabilities & Exploits (FR-30)
                </h2>
              </div>
              <DataLabelBadge label="synthetic" size="sm" />
            </div>

            <DataTable
              data={overviewData?.priority_findings || []}
              columns={priorityFindingsColumns}
              keyExtractor={(r, idx) => `${r.cve_id}-${r.asset_id}-${idx}`}
              pageSize={5}
              caption="High severity vulnerability findings mapped to infrastructure assets."
            />
          </section>

          {/* Primary Risk Drivers */}
          <section aria-label="Primary Risk Drivers" className="space-y-4">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xs">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3 mb-4">
                <div className="flex items-center gap-2">
                  <Flame className="h-5 w-5 text-indigo-600" />
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    Primary Loss Event Drivers (FR-09)
                  </h2>
                </div>
                <DataLabelBadge label="predicted" size="sm" />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {technicalData?.risk_drivers.slice(0, 6).map((driver, i) => (
                  <div
                    key={i}
                    className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/50 flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold text-indigo-700 dark:text-indigo-400">
                          {driver.cve_id}
                        </span>
                        <span className="font-mono text-[11px] bg-rose-50 text-rose-700 px-1.5 py-0.5 rounded font-bold">
                          CVSS {driver.cvss_score.toFixed(1)}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                        Asset: <span className="font-mono">{driver.asset_id}</span>
                      </p>
                    </div>
                    <div className="mt-2 pt-2 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between text-[11px]">
                      <span className="text-slate-500">{driver.driver_type}</span>
                      {driver.known_exploited && (
                        <span className="text-rose-600 font-semibold">In KEV</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
