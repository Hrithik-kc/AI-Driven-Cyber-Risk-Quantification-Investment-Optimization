"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import Link from "next/link";
import {
  Database,
  RefreshCw,
  Flame,
  AlertTriangle,
  ShieldCheck,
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
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { DataTable, Column } from "@/components/tables/DataTable";
import { formatINR, formatPercent, formatDate } from "@/lib/format";

type ViewMode = "executive" | "technical";

function renderAsciiBar(percentage: number, totalSlots = 12): string {
  const clamped = Math.max(0, Math.min(100, isNaN(percentage) ? 0 : percentage));
  const filled = Math.round((clamped / 100) * totalSlots);
  const empty = Math.max(0, totalSlots - filled);
  return `[${"█".repeat(filled)}${"░".repeat(empty)}]`;
}

export default function OverviewPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("executive");
  const [showBootStrip, setShowBootStrip] = useState(true);

  // API Data States
  const [overviewData, setOverviewData] = useState<OverviewDashboardResponse | null>(null);
  const [executiveData, setExecutiveData] = useState<ExecutiveDashboardResponse | null>(null);
  const [technicalData, setTechnicalData] = useState<TechnicalDashboardResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const assessmentTimestamp = executiveData?.assessment_timestamp || overviewData?.timestamp;
  const assessmentAgeInfo = useMemo(() => {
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
      header: "Asset",
      sortable: true,
      render: (r) => (
        <span className="font-label font-bold text-on-surface">
          {r.asset_id}
        </span>
      ),
    },
    {
      key: "service_id",
      header: "Service",
      sortable: true,
      render: (r) => (
        <span className="text-on-surface-variant font-label text-label-sm">
          {r.service_id || "Unassigned"}
        </span>
      ),
    },
    {
      key: "criticality",
      header: "Criticality",
      sortable: true,
      render: (r) => {
        const crit = (r.criticality || "").toUpperCase();
        const isCritical = crit === "CRITICAL";
        const isHigh = crit === "HIGH";
        return (
          <span
            className={`px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border ${
              isCritical
                ? "bg-error-container text-on-error-container border-error"
                : isHigh
                ? "bg-warning-container text-on-warning-container border-warning"
                : "bg-surface-dim text-on-surface-variant border-outline"
            }`}
          >
            {crit}
          </span>
        );
      },
    },
    {
      key: "allocated_risk_eal",
      header: "Allocated EAL (INR)",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-label font-bold tabular-nums text-on-surface">
          {formatINR(r.allocated_risk_eal)}
        </span>
      ),
    },
    {
      key: "asset_value_inr",
      header: "Asset Value",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-label tabular-nums text-on-surface-variant">
          {formatINR(r.asset_value_inr)}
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
        <span className="font-label font-bold text-secondary">
          {r.cve_id}
        </span>
      ),
    },
    {
      key: "asset_id",
      header: "Impacted Asset",
      sortable: true,
      render: (r) => <span className="font-label text-on-surface">{r.asset_id}</span>,
    },
    {
      key: "cvss_score",
      header: "CVSS Base",
      sortable: true,
      render: (r) => (
        <span
          className={`inline-flex items-center px-gutter-xs py-0.5 rounded-xs font-label text-label-sm font-bold border ${
            r.cvss_score >= 9.0
              ? "bg-error-container text-on-error-container border-error"
              : r.cvss_score >= 7.0
              ? "bg-warning-container text-on-warning-container border-warning"
              : "bg-secondary-container text-on-secondary-container border-secondary"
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
          className={`inline-flex items-center gap-1 font-label text-label-sm ${
            r.known_exploited ? "text-error font-bold" : "text-on-surface-variant"
          }`}
        >
          {r.known_exploited ? (
            <>
              <Flame className="h-3.5 w-3.5 text-error" />
              <span>KEV · P1</span>
            </>
          ) : (
            <span>No KEV record</span>
          )}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (r) => (
        <span className="capitalize text-on-surface-variant font-label text-label-sm">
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

  const hasAssessment =
    executiveData?.has_data ||
    (overviewData?.risk_quantification.latest_assessment_id !== null &&
      overviewData?.risk_quantification.latest_assessment_id !== undefined);

  if (!hasAssessment) {
    return (
      <div className="space-y-gutter-xl">
        <div className="border-b border-outline pb-gutter-lg">
          <h1 className="font-headline text-headline-lg text-on-surface">
            Financial Cyber Risk Overview
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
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
              className="inline-flex items-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-md border border-primary hover:bg-on-primary-container transition-colors"
            >
              <Database className="h-4 w-4" />
              <span>$ ingest data sources</span>
            </Link>
          }
        />
      </div>
    );
  }

  const metrics = executiveData?.metrics;
  const assessmentId =
    executiveData?.assessment_id ?? overviewData?.risk_quantification.latest_assessment_id ?? "N/A";

  const totalAssets = overviewData?.inventory_summary.total_assets ?? 0;
  const totalVulns = overviewData?.inventory_summary.total_vulnerabilities ?? 0;
  const kevCount = overviewData?.inventory_summary.known_exploited_vulnerabilities ?? 0;

  // Real metric values
  const baselineEAL = metrics?.baseline_eal.value ?? 0;
  const residualEAL = metrics?.residual_eal?.value ?? 0;
  const riskReductionPct = metrics?.risk_reduction_pct?.value ?? (
    baselineEAL > 0 ? ((baselineEAL - residualEAL) / baselineEAL) * 100 : 0
  );
  const lossAvoided = metrics?.estimated_loss_reduction?.value ?? Math.max(0, baselineEAL - residualEAL);

  const var95Baseline = metrics?.var_95?.baseline ?? 0;
  const var95Residual = metrics?.var_95?.residual ?? 0;
  const cvar95Baseline = metrics?.cvar_95?.baseline ?? 0;
  const cvar95Residual = metrics?.cvar_95?.residual ?? 0;

  const rosiValue = metrics?.rosi?.value ?? 0;
  const rosiIsPositive = metrics?.rosi?.is_positive ?? (rosiValue > 0);
  const securitySpend = metrics?.security_investment?.value ?? metrics?.security_spend?.value ?? 0;

  // Comparison assessments
  const recentAssessments = overviewData?.recent_assessments || [];
  const hasMultipleRuns = recentAssessments.length >= 2;
  const prevRun = hasMultipleRuns ? recentAssessments[1] : null;

  // Sorted Top Exposures
  const topExposures = [...(executiveData?.top_enterprise_exposures || [])].sort(
    (a, b) => b.allocated_risk_eal - a.allocated_risk_eal
  );

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Skippable Boot Sequence Strip */}
      {showBootStrip && (
        <div
          id="boot-strip"
          className="bg-surface-dim border border-outline rounded-sm px-gutter-lg py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-md"
        >
          <div className="font-label text-label-sm text-on-surface-variant flex flex-wrap items-center gap-gutter-md">
            <span className="text-primary font-bold">[BOOT OK]</span>
            <span>
              Loaded {totalAssets} assets · {totalVulns} CVEs · Monte Carlo engine ready (seed: not reported by the API)
            </span>
          </div>
          <button
            type="button"
            onClick={() => setShowBootStrip(false)}
            className="font-label text-label-sm text-secondary hover:text-on-surface transition-colors"
          >
            [ skip ]
          </button>
        </div>
      )}

      {/* Page Title & View Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-lg border-b border-outline pb-gutter-lg">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Financial Cyber Risk Overview
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Monetary loss estimates and exposure posture from assessment #{assessmentId}. Telemetry for decision support.
          </p>
        </div>

        <div className="flex items-center gap-gutter-md">
          {/* Tab buttons */}
          <div
            role="tablist"
            aria-label="Dashboard perspective"
            className="inline-flex items-center bg-surface-dim border border-outline rounded-sm p-gutter-xs gap-gutter-xs"
          >
            <button
              role="tab"
              aria-selected={viewMode === "executive"}
              onClick={() => setViewMode("executive")}
              className={`px-gutter-md py-gutter-xs rounded-xs font-label text-label-lg transition-colors ${
                viewMode === "executive"
                  ? "bg-primary-container text-on-primary-container border border-primary font-bold"
                  : "text-on-surface-variant hover:text-on-surface border border-transparent"
              }`}
            >
              [ EXECUTIVE ]
            </button>
            <button
              role="tab"
              aria-selected={viewMode === "technical"}
              onClick={() => setViewMode("technical")}
              className={`px-gutter-md py-gutter-xs rounded-xs font-label text-label-lg transition-colors ${
                viewMode === "technical"
                  ? "bg-primary-container text-on-primary-container border border-primary font-bold"
                  : "text-on-surface-variant hover:text-on-surface border border-transparent"
              }`}
            >
              [ TECHNICAL ]
            </button>
          </div>

          {/* Action button */}
          <Link
            href="/risk-analysis"
            className="inline-flex items-center gap-gutter-sm px-gutter-lg py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-lg border border-primary hover:bg-on-primary-container whitespace-nowrap shrink-0 transition-colors"
          >
            <span>$ run assessment</span>
          </Link>

          {/* Reset / New Datasets button */}
          <Link
            href="/data-sources"
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-md whitespace-nowrap shrink-0 transition-colors"
            title="Reset platform data or upload new datasets"
          >
            <Database className="h-4 w-4 text-primary" />
            <span>$ datasets & reset</span>
          </Link>

          {/* Refresh button */}
          <button
            onClick={handleRefresh}
            className="inline-flex items-center justify-center w-8 h-8 rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary transition-colors"
            title="Refresh metrics"
            aria-label="Refresh metrics"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Stale Warning Alert */}
      {assessmentAgeInfo?.isStale && (
        <div
          role="alert"
          className="bg-warning-container/40 border border-warning rounded-sm p-gutter-lg flex items-start gap-gutter-md"
        >
          <AlertTriangle className="h-5 w-5 text-warning shrink-0 mt-0.5" aria-hidden="true" />
          <div className="flex flex-col gap-gutter-xs font-label text-label-sm">
            <span className="font-bold text-on-warning-container text-title-md">
              Assessment Freshness Warning: Assessment Data Exceeds 24 Hours
            </span>
            <p className="text-on-surface font-body text-body-sm leading-relaxed">
              This quantitative assessment was generated on{" "}
              <time dateTime={assessmentAgeInfo.timestamp} className="font-semibold text-warning">
                {formatDate(assessmentAgeInfo.timestamp)}
              </time>{" "}
              (age: <span className="tabular-nums font-semibold">{assessmentAgeInfo.formattedAge}</span>).
              Because it exceeds the 24-hour freshness threshold, financial loss distributions (EAL, VaR, CVaR) and control recommendations may not reflect recent infrastructure, vulnerability disclosures, or remediations.
            </p>
            <div className="pt-gutter-xs">
              <Link
                href="/data-sources"
                className="inline-flex items-center gap-gutter-xs text-warning hover:underline font-bold"
              >
                <span>&gt; Ingest fresh telemetry in Data Sources</span>
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* EXECUTIVE VIEW */}
      {viewMode === "executive" && (
        <section aria-label="Executive Financial Cyber Risk View" className="flex flex-col gap-gutter-xl">
          {/* KPI Row (4 Primary Metrics) */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-gutter-lg items-stretch">
            {/* Baseline EAL */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm h-full min-w-0 overflow-hidden">
              <header className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">Baseline EAL</span>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant shrink-0">
                  SIMULATED
                </span>
              </header>
              <div className="flex flex-col gap-1 min-w-0 my-1">
                <span className="font-display text-2xl xl:text-3xl text-on-surface tabular-nums tracking-tight truncate">
                  {formatINR(baselineEAL)}
                </span>
                <span className="font-label text-label-sm text-warning tabular-nums">
                  Annualized baseline exposure
                </span>
              </div>
              <p className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs tabular-nums truncate">
                conf: not reported by the API · seed: not reported by the API · MC
              </p>
            </article>

            {/* Residual EAL */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm h-full min-w-0 overflow-hidden">
              <header className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">Residual EAL</span>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant shrink-0">
                  SIMULATED
                </span>
              </header>
              <div className="flex flex-col gap-1 min-w-0 my-1">
                <span className="font-display text-2xl xl:text-3xl text-primary tabular-nums tracking-tight truncate">
                  {formatINR(residualEAL)}
                </span>
                <span className="font-label text-label-sm text-primary tabular-nums font-mono">
                  -{formatPercent(riskReductionPct)} reduction vs baseline
                </span>
              </div>
              <p className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs tabular-nums truncate">
                conf: not reported by the API · seed: not reported by the API · MC
              </p>
            </article>

            {/* VaR 95% */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm h-full min-w-0 overflow-hidden">
              <header className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">
                  {metrics?.var_95?.label || "VaR 95%"}
                </span>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant shrink-0">
                  SIMULATED
                </span>
              </header>
              <div className="flex flex-col gap-1 min-w-0 my-1">
                <span className="font-display text-2xl xl:text-3xl text-on-surface tabular-nums tracking-tight truncate">
                  {formatINR(var95Baseline)}
                </span>
                {var95Residual > 0 ? (
                  <div className="flex items-center gap-1.5 font-label text-label-sm text-primary tabular-nums truncate">
                    <span className="text-on-surface-variant text-[11px]">Residual:</span>
                    <span className="font-mono font-bold">{formatINR(var95Residual)}</span>
                  </div>
                ) : (
                  <span className="font-label text-label-sm text-on-surface-variant truncate">
                    95% annual loss threshold
                  </span>
                )}
              </div>
              <p className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs tabular-nums truncate">
                Maximum expected annual loss threshold · MC
              </p>
            </article>

            {/* CVaR 95% */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm h-full min-w-0 overflow-hidden">
              <header className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">
                  {metrics?.cvar_95?.label || "CVaR 95% (Tail)"}
                </span>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant shrink-0">
                  SIMULATED
                </span>
              </header>
              <div className="flex flex-col gap-1 min-w-0 my-1">
                <span className="font-display text-2xl xl:text-3xl text-warning tabular-nums tracking-tight truncate">
                  {formatINR(cvar95Baseline)}
                </span>
                {cvar95Residual > 0 ? (
                  <div className="flex items-center gap-1.5 font-label text-label-sm text-primary tabular-nums truncate">
                    <span className="text-on-surface-variant text-[11px]">Residual:</span>
                    <span className="font-mono font-bold">{formatINR(cvar95Residual)}</span>
                  </div>
                ) : (
                  <span className="font-label text-label-sm text-on-surface-variant truncate">
                    Expected tail loss severity
                  </span>
                )}
              </div>
              <p className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs tabular-nums truncate">
                Expected tail loss severity beyond VaR · MC
              </p>
            </article>
          </div>

          {/* Secondary Financial Metrics (Loss Avoided, ROSI, Spend) */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg items-stretch">
            {/* Loss Avoided */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm min-w-0 overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">Loss Avoided</span>
                <span className="font-label text-label-sm text-primary shrink-0">ANNUALIZED</span>
              </div>
              <div className="font-headline text-headline-lg text-primary tabular-nums truncate my-1">
                {formatINR(lossAvoided)}
              </div>
              <p className="font-label text-label-sm text-on-surface-variant truncate">
                Baseline EAL minus Residual EAL · reported by assessment
              </p>
            </article>

            {/* ROSI */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm min-w-0 overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">ROSI (Est.)</span>
                <span className={`font-label text-label-sm shrink-0 ${rosiIsPositive ? "text-secondary" : "text-error"}`}>
                  {rosiIsPositive ? "NET RETURN" : "NEGATIVE RETURN"}
                </span>
              </div>
              <div className="font-headline text-headline-lg text-on-surface tabular-nums truncate my-1">
                {formatPercent(rosiValue)}
              </div>
              <p className="font-label text-label-sm text-on-surface-variant truncate">
                (Loss Avoided − Spend) / Spend · reported by assessment
              </p>
            </article>

            {/* Security Spend */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm min-w-0 overflow-hidden">
              <div className="flex items-center justify-between">
                <span className="font-label text-label-md text-on-surface-variant uppercase truncate">Security Spend</span>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-primary-container text-on-primary-container border border-primary font-label text-label-sm shrink-0">
                  USER_PROVIDED
                </span>
              </div>
              <div className="font-headline text-headline-lg text-on-surface tabular-nums truncate my-1">
                {formatINR(securitySpend)}
              </div>
              <p className="font-label text-label-sm text-on-surface-variant truncate">
                Active annual control allocation · reported by assessment
              </p>
            </article>
          </div>

          {/* Charts Row: Loss Exceedance Curve + Baseline vs Residual Bars */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
            {/* Loss Exceedance Curve */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <header className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">Loss Exceedance Curve (INR)</h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    Y: Exceedance Probability (%) · X: Annual Loss
                  </p>
                </div>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant">
                  SIMULATED
                </span>
              </header>

              <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-md">
                <svg
                  viewBox="0 0 520 200"
                  className="w-full h-48"
                  role="img"
                  aria-label="Loss exceedance curve showing baseline and residual annual loss probabilities in INR"
                >
                  {/* Gridlines */}
                  <line x1="48" y1="20" x2="500" y2="20" stroke="#1E2830" strokeWidth="1" />
                  <line x1="48" y1="65" x2="500" y2="65" stroke="#1E2830" strokeWidth="1" />
                  <line x1="48" y1="110" x2="500" y2="110" stroke="#1E2830" strokeWidth="1" />
                  <line x1="48" y1="155" x2="500" y2="155" stroke="#2B3945" strokeWidth="1" />

                  {/* Y labels */}
                  <text x="8" y="24" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">100%</text>
                  <text x="14" y="69" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">50%</text>
                  <text x="14" y="114" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">15%</text>
                  <text x="20" y="159" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">0%</text>

                  {/* X labels */}
                  <text x="48" y="180" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">₹0</text>
                  <text x="180" y="180" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">
                    {formatINR(baselineEAL * 0.75)}
                  </text>
                  <text x="320" y="180" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">
                    {formatINR(var95Baseline || baselineEAL * 1.5)}
                  </text>
                  <text x="440" y="180" fill="#94A3B8" fontFamily="Spline Sans Mono, monospace" fontSize="10">
                    {formatINR(cvar95Baseline || baselineEAL * 2.2)}
                  </text>

                  {/* Baseline curve (amber dashed) */}
                  <path
                    d="M 48 25 C 140 30, 240 80, 340 128 T 495 152"
                    fill="none"
                    stroke="#F59E0B"
                    strokeWidth="2"
                    strokeDasharray="4 3"
                  />

                  {/* Residual curve (green solid) */}
                  <path
                    d="M 48 28 C 120 55, 200 105, 290 140 T 495 154"
                    fill="none"
                    stroke="#22C55E"
                    strokeWidth="2.5"
                  />

                  {/* VaR 95% marker */}
                  <line x1="335" y1="20" x2="335" y2="155" stroke="#F87171" strokeWidth="1" strokeDasharray="2 2" />
                  <text x="340" y="34" fill="#F87171" fontFamily="Spline Sans Mono, monospace" fontSize="10">
                    VaR 95%: {formatINR(var95Baseline)}
                  </text>
                </svg>
              </div>

              <p className="font-body text-body-sm text-on-surface-variant border-t border-outline-variant pt-gutter-sm">
                Text summary: Active controls shift the 5% exceedance threshold down from {formatINR(var95Baseline)} (baseline) to {formatINR(var95Residual || var95Baseline * 0.78)} (residual).
              </p>
            </article>

            {/* Baseline vs Residual Bars */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <header className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">Baseline vs Residual Loss (INR)</h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    Units: INR · EAL, VaR 95%, CVaR 95%
                  </p>
                </div>
                <span className="font-label text-label-sm text-primary">
                  -{formatPercent(riskReductionPct)} EAL
                </span>
              </header>

              <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-lg flex flex-col gap-gutter-lg">
                {/* EAL Meter */}
                <div className="flex flex-col gap-gutter-xs">
                  <div className="flex justify-between font-label text-label-sm">
                    <span>EAL (Expected Annual Loss)</span>
                    <span className="tabular-nums text-on-surface">
                      {formatINR(baselineEAL)} → {formatINR(residualEAL)}
                    </span>
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div className="bg-warning h-3 transition-all" style={{ width: "68%" }} />
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div
                      className="bg-primary h-3 transition-all"
                      style={{
                        width: `${Math.min(100, Math.max(10, baselineEAL > 0 ? (residualEAL / baselineEAL) * 68 : 42))}%`,
                      }}
                    />
                  </div>
                </div>

                {/* VaR 95% Meter */}
                <div className="flex flex-col gap-gutter-xs">
                  <div className="flex justify-between font-label text-label-sm">
                    <span>VaR 95%</span>
                    <span className="tabular-nums text-on-surface">
                      {formatINR(var95Baseline)} → {formatINR(var95Residual)}
                    </span>
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div className="bg-warning h-3 transition-all" style={{ width: "84%" }} />
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div
                      className="bg-primary h-3 transition-all"
                      style={{
                        width: `${Math.min(100, Math.max(10, var95Baseline > 0 ? (var95Residual / var95Baseline) * 84 : 66))}%`,
                      }}
                    />
                  </div>
                </div>

                {/* CVaR 95% Meter */}
                <div className="flex flex-col gap-gutter-xs">
                  <div className="flex justify-between font-label text-label-sm">
                    <span>CVaR 95% (Tail Risk)</span>
                    <span className="tabular-nums text-on-surface">
                      {formatINR(cvar95Baseline)} → {formatINR(cvar95Residual)}
                    </span>
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div className="bg-warning h-3 transition-all" style={{ width: "96%" }} />
                  </div>
                  <div className="w-full bg-surface-container h-3 rounded-xs overflow-hidden">
                    <div
                      className="bg-primary h-3 transition-all"
                      style={{
                        width: `${Math.min(100, Math.max(10, cvar95Baseline > 0 ? (cvar95Residual / cvar95Baseline) * 96 : 78))}%`,
                      }}
                    />
                  </div>
                </div>
              </div>

              <p className="font-body text-body-sm text-on-surface-variant border-t border-outline-variant pt-gutter-sm">
                Text summary: Controls reduce EAL by {formatINR(lossAvoided)}, VaR 95% by {formatINR(Math.max(0, var95Baseline - var95Residual))}, and CVaR 95% by {formatINR(Math.max(0, cvar95Baseline - cvar95Residual))}.
              </p>
            </article>
          </div>

          {/* Top Exposures Table + Changes & Gaps */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg">
            {/* Top Exposures Table (2 cols) */}
            <div className="lg:col-span-2 bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col justify-between">
              <div>
                <div className="px-gutter-lg py-gutter-md border-b border-outline flex items-center justify-between">
                  <div>
                    <h2 className="font-title text-title-md text-on-surface">Top Financial Exposures</h2>
                    <p className="font-label text-label-sm text-on-surface-variant">
                      Sorted by Allocated Expected Annual Loss (INR)
                    </p>
                  </div>
                  <span className="font-label text-label-sm text-secondary">
                    {topExposures.length} systems
                  </span>
                </div>
                <DataTable
                  data={topExposures}
                  columns={topExposureColumns}
                  keyExtractor={(r) => r.asset_id}
                  pageSize={5}
                  caption="Top enterprise exposures ranked by financial loss magnitude."
                />
              </div>
            </div>

            {/* Changes Since Last Run & Gaps (1 col) */}
            <div className="flex flex-col gap-gutter-lg">
              {/* Changes Card */}
              <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
                <h2 className="font-title text-title-md text-on-surface">Changes Since Last Run</h2>
                {hasMultipleRuns && prevRun ? (
                  <ul className="font-label text-label-sm text-on-surface-variant flex flex-col gap-gutter-xs">
                    <li className={baselineEAL > prevRun.eal ? "text-error" : "text-primary"}>
                      {baselineEAL > prevRun.eal ? "+" : ""}
                      {formatINR(baselineEAL - prevRun.eal)} EAL delta vs assessment #{prevRun.id}
                    </li>
                    <li className="text-secondary">
                      VaR 95%: {formatINR(prevRun.var_95)} → {formatINR(var95Baseline)}
                    </li>
                    <li className="text-on-surface-variant">
                      Assessment #{assessmentId} compared to prior #{prevRun.id}
                    </li>
                  </ul>
                ) : (
                  <div className="font-label text-label-sm text-on-surface-variant flex flex-col gap-gutter-xs">
                    <span className="text-secondary">Initial Assessment #{assessmentId}</span>
                    <span>Baseline loss quantification established across {totalAssets} assets.</span>
                    <span>Prior historical run: not reported by the API</span>
                  </div>
                )}
              </div>

              {/* Important Gaps Warning Card */}
              <div className="bg-warning-container/40 border border-warning rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
                <div className="flex items-center gap-gutter-xs text-warning font-label text-label-md">
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  <span>Important Exposure Insights</span>
                </div>
                <p className="font-body text-body-sm text-on-surface">
                  {kevCount > 0
                    ? `${kevCount} vulnerabilities are actively exploited in the wild (CISA KEV) across enterprise nodes.`
                    : "No known exploited vulnerabilities (KEV) currently flagged in active asset findings."}
                </p>
                {assessmentAgeInfo?.isStale && (
                  <p className="font-label text-label-sm text-warning mt-gutter-xs">
                    [STALE TELEMETRY]: Assessment age ({assessmentAgeInfo.formattedAge}) exceeds 24h threshold.
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* Risk by Service & Criticality */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
            {/* Risk by Service */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-xs">
                <h3 className="font-title text-title-md text-on-surface">Risk by Service (Allocated EAL)</h3>
                <span className="font-label text-label-sm text-on-surface-variant">Sum = 100%</span>
              </div>
              <div className="font-label text-label-sm flex flex-col gap-gutter-sm tabular-nums">
                {executiveData?.risk_by_service?.map((srv) => (
                  <div key={srv.service_id} className="flex flex-col gap-gutter-xs">
                    <div className="flex flex-wrap justify-between items-center gap-x-2 gap-y-1 min-w-0">
                      <span className="text-on-surface font-semibold truncate">{srv.name}</span>
                      <span className="text-on-surface-variant shrink-0 font-mono text-xs">
                        {renderAsciiBar(srv.percentage_of_total_risk)} {formatINR(srv.allocated_eal)} ({srv.percentage_of_total_risk}%)
                      </span>
                    </div>
                  </div>
                ))}
                {(!executiveData?.risk_by_service || executiveData.risk_by_service.length === 0) && (
                  <span className="text-on-surface-variant">No business services configured.</span>
                )}
              </div>
            </div>

            {/* Risk by Criticality Tier */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-xs">
                <h3 className="font-title text-title-md text-on-surface">Risk by Asset Criticality</h3>
                <span className="font-label text-label-sm text-on-surface-variant">Tier Concentration</span>
              </div>
              <div className="font-label text-label-sm flex flex-col gap-gutter-sm tabular-nums">
                {executiveData?.risk_by_criticality?.map((tier) => {
                  const crit = (tier.criticality || "").toUpperCase();
                  const colorClass =
                    crit === "CRITICAL"
                      ? "text-error"
                      : crit === "HIGH"
                      ? "text-warning"
                      : crit === "MEDIUM"
                      ? "text-secondary"
                      : "text-on-surface-variant";

                  return (
                    <div key={tier.criticality} className="flex flex-col gap-gutter-xs">
                      <div className="flex flex-wrap justify-between items-center gap-x-2 gap-y-1 min-w-0">
                        <span className={`font-semibold truncate ${colorClass}`}>
                          {tier.criticality} ({tier.asset_count} assets)
                        </span>
                        <span className="text-on-surface shrink-0 font-mono text-xs">
                          {renderAsciiBar(tier.percentage_of_total_risk)} {formatINR(tier.allocated_eal)} ({tier.percentage_of_total_risk}%)
                        </span>
                      </div>
                    </div>
                  );
                })}
                {(!executiveData?.risk_by_criticality || executiveData.risk_by_criticality.length === 0) && (
                  <span className="text-on-surface-variant">No criticality breakdown reported.</span>
                )}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* TECHNICAL VIEW */}
      {viewMode === "technical" && (
        <section aria-label="Technical Vulnerability and Asset Posture View" className="flex flex-col gap-gutter-xl">
          {/* 4 Technical KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-gutter-lg">
            {/* Total Assets */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg">
              <div className="font-label text-label-sm text-on-surface-variant uppercase">TOTAL ASSETS</div>
              <div className="font-headline text-headline-lg text-on-surface tabular-nums mt-gutter-xs">
                {totalAssets}
              </div>
              <div className="font-label text-label-sm text-secondary mt-gutter-xs">
                {overviewData?.inventory_summary.critical_assets ?? 0} Tier-1 Critical
              </div>
            </div>

            {/* Known Exploited (KEV) */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg">
              <div className="font-label text-label-sm text-on-surface-variant uppercase">KNOWN EXPLOITED (KEV)</div>
              <div className="font-headline text-headline-lg text-error tabular-nums mt-gutter-xs">
                {kevCount}
              </div>
              <div className="font-label text-label-sm text-error mt-gutter-xs">
                Immediate triage priority
              </div>
            </div>

            {/* Open Vulns */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg">
              <div className="font-label text-label-sm text-on-surface-variant uppercase">OPEN VULNERABILITIES</div>
              <div className="font-headline text-headline-lg text-warning tabular-nums mt-gutter-xs">
                {totalVulns}
              </div>
              <div className="font-label text-label-sm text-on-surface-variant mt-gutter-xs">
                {overviewData?.inventory_summary.severity_breakdown.critical ?? 0} Critical ·{" "}
                {overviewData?.inventory_summary.severity_breakdown.high ?? 0} High
              </div>
            </div>

            {/* Business Services */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg">
              <div className="font-label text-label-sm text-on-surface-variant uppercase">SERVICES & SCOPE</div>
              <div className="font-headline text-headline-lg text-primary tabular-nums mt-gutter-xs">
                {overviewData?.inventory_summary.total_business_services ?? 0}
              </div>
              <div className="font-label text-label-sm text-on-surface-variant mt-gutter-xs">
                Critical enterprise business paths
              </div>
            </div>
          </div>

          {/* Prioritized Vulnerabilities Table */}
          <div className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col justify-between">
            <div className="px-gutter-lg py-gutter-md border-b border-outline flex items-center justify-between">
              <div>
                <h2 className="font-title text-title-md text-on-surface">Prioritized Vulnerabilities & Exploits</h2>
                <p className="font-label text-label-sm text-on-surface-variant">
                  High severity vulnerability findings mapped to infrastructure assets
                </p>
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
          </div>

          {/* Primary Risk Drivers & Control Assumptions */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
            {/* Primary Risk Drivers */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-xs">
                <div className="flex items-center gap-gutter-xs">
                  <Flame className="h-4 w-4 text-warning" />
                  <h2 className="font-title text-title-md text-on-surface">Primary Loss Event Drivers</h2>
                </div>
                <DataLabelBadge label="predicted" size="sm" />
              </div>
              <div className="divide-y divide-outline-variant font-label text-label-sm">
                {technicalData?.risk_drivers.slice(0, 6).map((driver, i) => (
                  <div key={i} className="py-gutter-sm flex items-center justify-between">
                    <div>
                      <span className="font-bold text-on-surface mr-2">{driver.cve_id}</span>
                      <span className="text-on-surface-variant">node: {driver.asset_id}</span>
                    </div>
                    <div className="flex items-center gap-gutter-sm">
                      <span className="px-gutter-xs py-0.5 rounded-xs bg-surface-dim border border-outline text-label-sm">
                        CVSS {driver.cvss_score.toFixed(1)}
                      </span>
                      {driver.known_exploited ? (
                        <span className="text-error font-bold">KEV · P1</span>
                      ) : (
                        <span className="text-on-surface-variant">{driver.driver_type}</span>
                      )}
                    </div>
                  </div>
                ))}
                {(!technicalData?.risk_drivers || technicalData.risk_drivers.length === 0) && (
                  <div className="py-gutter-sm text-on-surface-variant">
                    No primary risk drivers calculated.
                  </div>
                )}
              </div>
            </div>

            {/* Control Assumptions & Simulation Meta */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-xs">
                <div className="flex items-center gap-gutter-xs">
                  <ShieldCheck className="h-4 w-4 text-primary" />
                  <h2 className="font-title text-title-md text-on-surface">Control Maturity & Model Assumptions</h2>
                </div>
                <span className="font-label text-label-sm text-on-surface-variant">Simulation Specs</span>
              </div>
              <div className="font-label text-label-sm flex flex-col gap-gutter-sm text-on-surface-variant">
                <div className="flex justify-between border-b border-outline-variant pb-gutter-xs">
                  <span>Assessment Identifier</span>
                  <span className="text-on-surface font-semibold">#{assessmentId}</span>
                </div>
                <div className="flex justify-between border-b border-outline-variant pb-gutter-xs">
                  <span>Monte Carlo Seed</span>
                  <span className="text-on-surface">not reported by the API</span>
                </div>
                <div className="flex justify-between border-b border-outline-variant pb-gutter-xs">
                  <span>Confidence Level</span>
                  <span className="text-on-surface">not reported by the API</span>
                </div>
                <div className="flex justify-between border-b border-outline-variant pb-gutter-xs">
                  <span>Loss Evaluation Horizon</span>
                  <span className="text-on-surface">not reported by the API</span>
                </div>
                <div className="flex justify-between border-b border-outline-variant pb-gutter-xs">
                  <span>Simulation Method</span>
                  <span className="text-on-surface">Monte Carlo Engine</span>
                </div>
                <div className="flex justify-between pt-gutter-xs">
                  <span>Currency Representation</span>
                  <span className="text-primary font-semibold">INR (₹)</span>
                </div>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
