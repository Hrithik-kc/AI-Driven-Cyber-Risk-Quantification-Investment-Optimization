"use client";

import React, { useState, useCallback } from "react";
import {
  Activity,
  Flame,
  AlertTriangle,
  ShieldOff,
  Zap,
  Play,
  TrendingUp,
  RefreshCw,
  Info,
} from "lucide-react";
import {
  runStressTests,
  StressTestResponse,
  StressedScenarioResult,
} from "@/lib/api/scenarios";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatPercent } from "@/lib/format";

export default function ScenariosPage() {
  const [results, setResults] = useState<StressTestResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Parameter controls
  const [lef, setLef] = useState<number>(0.35);
  const [lmMean, setLmMean] = useState<number>(2500000);
  const [lmStd, setLmStd] = useState<number>(1.2);

  const executeTests = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await runStressTests({
        lef,
        lm_mean: lmMean,
        lm_std: lmStd,
        iterations: 10000,
        seed: 42,
        scenarios: [
          { scenario_type: "increased_threat_frequency", frequency_multiplier: 2.0 },
          { scenario_type: "reduced_control_effectiveness", effectiveness_multiplier: 0.5 },
          { scenario_type: "increased_loss_severity", severity_multiplier: 1.5 },
          { scenario_type: "combined_stress", frequency_multiplier: 2.0, severity_multiplier: 1.5, effectiveness_multiplier: 0.5 },
          { scenario_type: "control_failure", failed_controls: ["ALL"] },
        ],
      });
      setResults(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Stress test execution failed";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [lef, lmMean, lmStd]);

  // Run on mount once
  React.useEffect(() => {
    executeTests();
  }, [executeTests]);

  const columns: Column<StressedScenarioResult>[] = [
    {
      key: "name",
      header: "Stress Condition",
      sortable: true,
      render: (row) => (
        <div>
          <div className="font-semibold text-slate-900 dark:text-white">{row.name}</div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">{row.description}</div>
        </div>
      ),
    },
    {
      key: "stressed_metrics.eal",
      header: "Stressed EAL",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono font-bold text-slate-900 dark:text-slate-100">
          {formatINR(row.stressed_metrics.eal)}
        </span>
      ),
    },
    {
      key: "stressed_metrics.var_95",
      header: "Stressed VaR-95",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono text-slate-700 dark:text-slate-300">
          {formatINR(row.stressed_metrics.var_95)}
        </span>
      ),
    },
    {
      key: "absolute_changes.delta_eal",
      header: "EAL Increase (Δ)",
      sortable: true,
      align: "right",
      render: (row) => {
        const delta = row.absolute_changes.delta_eal;
        return (
          <span className="font-mono font-medium text-rose-600 dark:text-rose-400">
            +{formatINR(delta)}
          </span>
        );
      },
    },
    {
      key: "percentage_changes.pct_change_eal",
      header: "% Change",
      sortable: true,
      align: "center",
      render: (row) => {
        const pct = row.percentage_changes.pct_change_eal;
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-900">
            +{formatPercent(pct, 1)}
          </span>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Scenarios & Stress Testing Suite
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Simulate adverse threat spikes, control degradation, and fat-tail losses (FR-12 & FR-27).
          </p>
        </div>
        <button
          onClick={executeTests}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white shadow-md disabled:opacity-50 transition-colors"
        >
          <Play className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          {loading ? "Simulating Suite..." : "Run Stress Suite"}
        </button>
      </div>

      {/* Preset Scenarios Description */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
        <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100 mb-1">
            <Flame className="h-4 w-4 text-rose-500" />
            2x Threat Rate
          </div>
          <p className="text-[11px] text-slate-500">Doubles annual frequency of loss events.</p>
        </div>

        <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100 mb-1">
            <ShieldOff className="h-4 w-4 text-amber-500" />
            -50% Control Efficacy
          </div>
          <p className="text-[11px] text-slate-500">Halves risk mitigation of installed controls.</p>
        </div>

        <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100 mb-1">
            <AlertTriangle className="h-4 w-4 text-orange-500" />
            1.5x Loss Severity
          </div>
          <p className="text-[11px] text-slate-500">50% higher cost per compromise incident.</p>
        </div>

        <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100 mb-1">
            <Zap className="h-4 w-4 text-purple-500" />
            Combined Adverse
          </div>
          <p className="text-[11px] text-slate-500">Simultaneous frequency, severity & control shock.</p>
        </div>

        <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100 mb-1">
            <Activity className="h-4 w-4 text-red-500" />
            Control Outage
          </div>
          <p className="text-[11px] text-slate-500">Zero control mitigation baseline comparison.</p>
        </div>
      </div>

      {/* Main Results */}
      {loading ? (
        <StateView state="loading" message="Executing 50,000 Monte Carlo draws across 5 stress scenarios..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={executeTests} />
      ) : results ? (
        <div className="space-y-6">
          {/* Summary Row */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              title="Baseline EAL"
              value={formatINR(results.baseline_metrics.eal)}
              subtitle="Current operational condition"
              dataLabel="simulated"
            />
            <MetricCard
              title="Max Stressed Increase"
              value={`+${formatINR(results.summary.max_eal_increase)}`}
              subtitle="Worst-case delta above baseline"
              dataLabel="simulated"
            />
            <MetricCard
              title="Worst Case Scenario"
              value={results.summary.worst_case_scenario?.scenario_type.replace(/_/g, " ").toUpperCase() || "N/A"}
              subtitle="Most severe financial impact"
              dataLabel="simulated"
            />
          </div>

          {/* Table */}
          <DataTable
            data={results.scenarios}
            columns={columns}
            keyExtractor={(row) => row.scenario_type}
            pageSize={10}
            caption="Stress testing scenario evaluation"
          />

          {/* Explanation note */}
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-start gap-3">
            <Info className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" />
            <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1">
              <p className="font-semibold text-slate-900 dark:text-slate-200">
                Stress Testing Methodology (PRD Section 5.8)
              </p>
              <p>
                Stress tests systematically alter underlying probability distributions (Poisson rate and lognormal parameterization) to expose tail risk vulnerabilities and test capital reserves under extreme conditions without code alteration.
              </p>
            </div>
          </div>
        </div>
      ) : (
        <StateView
          state="empty"
          title="No stress test results yet"
          message="Click 'Run Stress Suite' to evaluate the standard scenarios."
        />
      )}
    </div>
  );
}
