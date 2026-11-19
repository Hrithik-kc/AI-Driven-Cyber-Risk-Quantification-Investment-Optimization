"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Calculator,
  Coins,
  ShieldCheck,
  TrendingDown,
  Percent,
  CheckCircle2,
  AlertTriangle,
  Play,
  RotateCcw,
  Sliders,
  Check,
  Clock,
  ListFilter,
} from "lucide-react";
import {
  optimizeInvestments,
  listRecommendations,
  updateRecommendationStatus,
  OptimizationResult,
  RecommendationItem,
  ControlItem,
} from "@/lib/api/investments";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatPercent } from "@/lib/format";

type TabMode = "optimizer" | "remediation";

export default function InvestmentsPage() {
  const [activeTab, setActiveTab] = useState<TabMode>("optimizer");

  // Optimizer state
  const [budget, setBudget] = useState<number>(1000000);
  const [optResult, setOptResult] = useState<OptimizationResult | null>(null);
  const [optimizing, setOptimizing] = useState(false);
  const [optError, setOptError] = useState<string | null>(null);

  // Recommendations state
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [recsLoading, setRecsLoading] = useState(true);
  const [recsError, setRecsError] = useState<string | null>(null);

  const runOptimizer = useCallback(async (customBudget?: number) => {
    setOptimizing(true);
    setOptError(null);
    try {
      const b = customBudget !== undefined ? customBudget : budget;
      const res = await optimizeInvestments({ budget: b });
      setOptResult(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Optimization failed";
      setOptError(msg);
    } finally {
      setOptimizing(false);
    }
  }, [budget]);

  const fetchRecommendations = useCallback(async () => {
    setRecsLoading(true);
    setRecsError(null);
    try {
      const res = await listRecommendations();
      setRecommendations(res.recommendations || []);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load recommendations";
      setRecsError(msg);
    } finally {
      setRecsLoading(false);
    }
  }, []);

  useEffect(() => {
    runOptimizer();
    fetchRecommendations();
  }, [runOptimizer, fetchRecommendations]);

  const handleStatusChange = async (recId: string | undefined, newStatus: string) => {
    if (!recId) return;
    try {
      await updateRecommendationStatus(recId, newStatus);
      await fetchRecommendations();
    } catch (err) {
      console.error("Failed to update status", err);
    }
  };

  const controlColumns: Column<ControlItem>[] = [
    {
      key: "name",
      header: "Selected Control",
      sortable: true,
      render: (row) => (
        <div>
          <div className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            {row.name}
          </div>
          {row.rationale && (
            <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{row.rationale}</div>
          )}
        </div>
      ),
    },
    {
      key: "cost",
      header: "Implementation Cost",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono font-medium text-slate-900 dark:text-slate-100">
          {formatINR(row.cost)}
        </span>
      ),
    },
    {
      key: "effectiveness",
      header: "Modeled Effectiveness",
      sortable: true,
      align: "center",
      render: (row) => (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-emerald-100 dark:bg-emerald-950/70 text-emerald-700 dark:text-emerald-400">
          {(row.effectiveness * 100).toFixed(0)}% Reduction
        </span>
      ),
    },
  ];

  const recColumns: Column<RecommendationItem>[] = [
    {
      key: "action_type",
      header: "Action / Scope",
      sortable: true,
      render: (row) => (
        <div>
          <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
            {row.action_type}
          </span>
          {row.cve_id && (
            <span className="ml-2 font-mono text-xs text-indigo-600 dark:text-indigo-400">
              {row.cve_id}
            </span>
          )}
          <div className="text-xs text-slate-700 dark:text-slate-300 mt-1 font-medium">
            {row.description}
          </div>
        </div>
      ),
    },
    {
      key: "priority",
      header: "Priority",
      sortable: true,
      render: (row) => {
        const p = row.priority?.toLowerCase();
        const colors =
          p === "critical"
            ? "bg-rose-100 dark:bg-rose-950 text-rose-700 dark:text-rose-400"
            : p === "high"
            ? "bg-amber-100 dark:bg-amber-950 text-amber-700 dark:text-amber-400"
            : "bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-400";
        return (
          <span className={`inline-flex px-2 py-0.5 rounded text-[10px] font-bold ${colors}`}>
            {row.priority}
          </span>
        );
      },
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (row) => (
        <select
          value={row.status}
          onChange={(e) => handleStatusChange(row.recommendation_id || (row.id as any)?.toString(), e.target.value)}
          className="px-2 py-1 text-xs rounded bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300"
        >
          <option value="recommended">Recommended</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="accepted_risk">Accepted Risk</option>
        </select>
      ),
    },
    {
      key: "risk_reduction_eal",
      header: "EAL Reduction",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono text-xs text-emerald-600 dark:text-emerald-400 font-semibold">
          {row.risk_reduction_eal ? `-${formatINR(row.risk_reduction_eal)}` : "TBD"}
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
            Investment Optimization & Remediation
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Budget-constrained 0/1 integer linear programming (PuLP) & prioritized mitigations (FR-14, FR-15, FR-28).
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="flex p-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-semibold">
          <button
            onClick={() => setActiveTab("optimizer")}
            className={`px-3 py-1.5 rounded-md transition-colors ${
              activeTab === "optimizer"
                ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-2xs"
                : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Portfolio Optimizer
          </button>
          <button
            onClick={() => setActiveTab("remediation")}
            className={`px-3 py-1.5 rounded-md transition-colors ${
              activeTab === "remediation"
                ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-2xs"
                : "text-slate-600 dark:text-slate-400"
            }`}
          >
            Remediation Actions ({recommendations.length})
          </button>
        </div>
      </div>

      {activeTab === "optimizer" ? (
        <div className="space-y-6">
          {/* Interactive Budget Slider */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
              <div className="flex items-center gap-2">
                <Sliders className="h-5 w-5 text-indigo-500" />
                <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Security Investment Budget Constraint
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-400">Budget Ceiling:</span>
                <span className="text-sm font-mono font-bold text-indigo-600 dark:text-indigo-400">
                  {formatINR(budget)}
                </span>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-4 items-center">
              <input
                type="range"
                min="100000"
                max="5000000"
                step="50000"
                value={budget}
                onChange={(e) => setBudget(parseFloat(e.target.value))}
                className="w-full h-2 bg-slate-200 dark:bg-slate-800 rounded-lg appearance-none cursor-pointer accent-indigo-600"
              />
              <button
                onClick={() => runOptimizer()}
                disabled={optimizing}
                className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white shadow-md disabled:opacity-50 shrink-0 transition-colors"
              >
                <Play className={`h-3.5 w-3.5 ${optimizing ? "animate-spin" : ""}`} />
                {optimizing ? "Solving Knapsack..." : "Optimize Portfolio"}
              </button>
            </div>
          </div>

          {optError ? (
            <StateView state="error" message={optError} onRetry={() => runOptimizer()} />
          ) : optResult ? (
            <>
              {/* Summary Metrics */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <MetricCard
                  title="Proposed Spend"
                  value={formatINR(optResult.total_cost)}
                  subtitle={`Remaining Budget: ${formatINR(optResult.remaining_budget)}`}
                  dataLabel="user_provided"
                />
                <MetricCard
                  title="Residual EAL"
                  value={formatINR(optResult.residual_eal)}
                  subtitle={`Baseline: ${formatINR(optResult.baseline_eal)}`}
                  dataLabel="simulated"
                />
                <MetricCard
                  title="Modeled Loss Reduction"
                  value={formatINR(optResult.estimated_eal_reduction)}
                  subtitle="Mitigated financial exposure"
                  dataLabel="simulated"
                />
                <MetricCard
                  title="Return on Security Investment (ROSI)"
                  value={formatPercent(optResult.rosi || 0, 1)}
                  subtitle="Annualized net security benefit"
                  dataLabel="simulated"
                />
              </div>

              {/* Selected Controls Table */}
              <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Optimal Control Portfolio ({optResult.selected_controls.length} Controls Selected)
                  </h3>
                  <span className="text-xs text-slate-500 font-mono">0/1 Integer Linear Program</span>
                </div>

                {optResult.selected_controls.length > 0 ? (
                  <DataTable
                    data={optResult.selected_controls}
                    columns={controlColumns}
                    keyExtractor={(row) => row.id}
                    pageSize={10}
                    caption="Selected security investments"
                  />
                ) : (
                  <p className="text-xs text-slate-400 py-6 text-center">
                    No controls feasible within budget. Consider increasing budget ceiling.
                  </p>
                )}
              </div>
            </>
          ) : null}
        </div>
      ) : (
        /* Remediation Actions Tab */
        <div className="space-y-6">
          {recsLoading ? (
            <StateView state="loading" message="Loading remediation recommendations..." />
          ) : recsError ? (
            <StateView state="error" message={recsError} onRetry={fetchRecommendations} />
          ) : recommendations.length === 0 ? (
            <StateView
              state="empty"
              title="No recommendations generated"
              message="No outstanding remediation actions recorded."
            />
          ) : (
            <DataTable
              data={recommendations}
              columns={recColumns}
              keyExtractor={(row, idx) => row.recommendation_id || idx}
              pageSize={10}
              caption="Prioritized remediation actions list"
            />
          )}
        </div>
      )}
    </div>
  );
}
