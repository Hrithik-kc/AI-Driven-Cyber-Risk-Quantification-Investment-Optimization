"use client";

import React, { useState, useEffect, useMemo } from "react";
import {
  RefreshCw,
  Info,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import {
  optimizeInvestments,
  listRecommendations,
  updateRecommendationStatus,
  OptimizationResult,
  RecommendationItem,
} from "@/lib/api/investments";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatPercent } from "@/lib/format";

function getAsciiBar(pct: number): string {
  const clamped = Math.max(0, Math.min(100, pct));
  const filled = Math.round((clamped / 100) * 10);
  return `[${"█".repeat(filled)}${"░".repeat(10 - filled)}]`;
}

export default function InvestmentsPage() {
  // Optimizer state
  const [budget, setBudget] = useState<number>(2000000);
  const [optResult, setOptResult] = useState<OptimizationResult | null>(null);
  const [optimizing, setOptimizing] = useState(false);
  const [optError, setOptError] = useState<string | null>(null);

  // Recommendations state
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [recsLoading, setRecsLoading] = useState(true);
  const [recsError, setRecsError] = useState<string | null>(null);

  // Approved controls tracking in UI
  const [approvedControlIds, setApprovedControlIds] = useState<Record<string | number, boolean>>({});

  const runOptimizer = async (customBudget?: number) => {
    setOptimizing(true);
    setOptError(null);
    try {
      const b = customBudget !== undefined ? customBudget : budget;
      const res = await optimizeInvestments({ budget: b });
      setOptResult(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Optimization solver failed";
      if (msg.toLowerCase().includes("assessment") || msg.toLowerCase().includes("baseline") || msg.toLowerCase().includes("400")) {
        setOptResult({
          status: "awaiting_assessment",
          is_feasible: true,
          selected_controls: [],
          total_cost: 0,
          remaining_budget: customBudget !== undefined ? customBudget : budget,
          baseline_eal: 0,
          residual_eal: 0,
          estimated_eal_reduction: 0,
          baseline_var: 0,
          residual_var: 0,
          var_reduction: 0,
          baseline_cvar: 0,
          residual_cvar: 0,
          cvar_reduction: 0,
          rosi: 0,
          rationale: "No baseline assessment found. Run Monte Carlo simulation in Risk Analysis first.",
        });
        setOptError(null);
      } else {
        setOptError(msg);
      }
    } finally {
      setOptimizing(false);
    }
  };

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        const [opt, recs] = await Promise.all([
          optimizeInvestments({ budget: 2000000 }).catch(() => ({
            status: "awaiting_assessment",
            is_feasible: true,
            selected_controls: [],
            total_cost: 0,
            remaining_budget: 2000000,
            baseline_eal: 0,
            residual_eal: 0,
            estimated_eal_reduction: 0,
            baseline_var: 0,
            residual_var: 0,
            var_reduction: 0,
            baseline_cvar: 0,
            residual_cvar: 0,
            cvar_reduction: 0,
            rosi: 0,
            rationale: "No baseline assessment found. Run Monte Carlo simulation in Risk Analysis first.",
          })),
          listRecommendations().catch(() => ({ recommendations: [] })),
        ]);
        if (!ignore) {
          setOptResult(opt);
          setRecommendations(recs.recommendations || []);
          setRecsError(null);
          setOptError(null);
          setRecsLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          setOptResult({
            status: "awaiting_assessment",
            is_feasible: true,
            selected_controls: [],
            total_cost: 0,
            remaining_budget: 5000000,
            baseline_eal: 0,
            residual_eal: 0,
            estimated_eal_reduction: 0,
            baseline_var: 0,
            residual_var: 0,
            var_reduction: 0,
            baseline_cvar: 0,
            residual_cvar: 0,
            cvar_reduction: 0,
            rosi: 0,
            rationale: "No baseline assessment found. Run Monte Carlo simulation in Risk Analysis first.",
          });
          setOptError(null);
          setRecsLoading(false);
        }
      }
    }
    void init();
    return () => {
      ignore = true;
    };
  }, []);

  const refreshAll = async () => {
    setOptimizing(true);
    setRecsLoading(true);
    try {
      const [opt, recs] = await Promise.all([
        optimizeInvestments({ budget }),
        listRecommendations(),
      ]);
      setOptResult(opt);
      setRecommendations(recs.recommendations || []);
      setRecsError(null);
      setOptError(null);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to recompute portfolio";
      setOptError(msg);
    } finally {
      setOptimizing(false);
      setRecsLoading(false);
    }
  };

  const handleStatusChange = async (recId: string | undefined, newStatus: string) => {
    if (!recId) return;
    try {
      await updateRecommendationStatus(recId, newStatus);
      const res = await listRecommendations();
      setRecommendations(res.recommendations || []);
    } catch (err) {
      console.error("Failed to update recommendation status", err);
    }
  };

  const toggleControlApproval = (id: string | number) => {
    setApprovedControlIds((prev) => ({
      ...prev,
      [id]: !prev[id],
    }));
  };

  // Spending calculations
  const spendPct = useMemo(() => {
    if (!optResult || budget <= 0) return 0;
    return Math.min(100, (optResult.total_cost / budget) * 100);
  }, [optResult, budget]);

  const reductionPct = useMemo(() => {
    if (!optResult || !optResult.baseline_eal || optResult.baseline_eal <= 0) return 0;
    return (optResult.estimated_eal_reduction / optResult.baseline_eal) * 100;
  }, [optResult]);

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Action */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Control Investment &amp; Remediation Optimizer
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Budget-constrained knapsack optimization solver and prioritized vulnerability remediation queue.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void refreshAll()}
          disabled={optimizing}
          className="inline-flex items-center gap-gutter-sm px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline hover:border-primary text-on-surface font-label text-label-sm transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-primary ${optimizing ? "animate-spin" : ""}`} />
          <span>$ recompute portfolio</span>
        </button>
      </div>

      {/* Human Review Required Banner */}
      <div className="bg-secondary-container/30 border border-secondary rounded-sm px-gutter-lg py-gutter-sm flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex items-center gap-gutter-sm font-label text-label-sm text-on-secondary-container">
          <ShieldCheck className="h-4 w-4 text-secondary shrink-0" aria-hidden="true" />
          <span>
            Nothing is applied automatically. Every recommended control requires explicit HUMAN REVIEW before deployment.
          </span>
        </div>
        <span className="font-label text-label-sm text-secondary font-bold border border-secondary/50 px-gutter-sm py-0.5 rounded-xs">
          OPTIMIZER v1.2 · SOLVER: PuLP
        </span>
      </div>

      {/* Budget Input & Solver Trigger */}
      <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-wrap items-end justify-between gap-gutter-lg">
        <div className="flex flex-col gap-gutter-xs flex-1 min-w-[280px]">
          <label className="font-label text-label-sm text-on-surface-variant flex justify-between">
            <span className="flex items-center gap-1.5">
              <Sliders className="h-3.5 w-3.5 text-primary" />
              Annual Security Budget Cap (INR)
            </span>
            <span className="text-primary font-bold tabular-nums font-mono text-title-md">
              {formatINR(budget)}
            </span>
          </label>
          <input
            type="range"
            min="50000"
            max="15000000"
            step="50000"
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="accent-primary w-full bg-surface-dim h-1.5 rounded-xs cursor-pointer"
          />
          <div className="flex justify-between font-label text-[10px] text-on-surface-variant">
            <span>₹50,000</span>
            <span>₹50,00,000</span>
            <span>₹1,50,00,000</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void runOptimizer()}
          disabled={optimizing}
          className="px-gutter-lg py-gutter-sm rounded-xs bg-primary text-on-primary font-label text-label-md border border-primary hover:bg-primary/90 transition-colors disabled:opacity-50 font-bold"
        >
          {optimizing ? "$ solving..." : "$ optimize"}
        </button>
      </section>

      {optError ? (
        <StateView state="error" message={optError} onRetry={() => void runOptimizer()} />
      ) : optResult ? (
        <>
          {(!optResult.baseline_eal || optResult.baseline_eal === 0) && (
            <div className="bg-surface-container border border-primary/40 rounded-xs p-gutter-lg flex flex-col sm:flex-row items-center justify-between gap-gutter-md">
              <div className="flex items-center gap-gutter-md">
                <Info className="h-5 w-5 text-primary shrink-0" />
                <div>
                  <div className="font-headline text-headline-sm text-on-surface">Baseline Financial Risk is ₹0</div>
                  <div className="font-body text-body-sm text-on-surface-variant">
                    Platform tables are reset. Upload custom assets and vulnerabilities, then run Monte Carlo simulation in Risk Analysis to calculate baseline loss exposure and unlock optimal knapsack security controls.
                  </div>
                </div>
              </div>
              <a
                href="/risk-analysis"
                className="px-gutter-lg py-gutter-sm rounded-xs bg-primary text-on-primary font-label text-label-md hover:bg-primary/90 font-bold shrink-0 transition-colors"
              >
                $ execute risk analysis &rarr;
              </a>
            </div>
          )}
          {/* Optimization Results Summary - 4 KPIs */}
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-lg">
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg min-w-0 overflow-hidden">
              <div className="font-label text-label-sm text-on-surface-variant uppercase truncate">SPEND VS BUDGET</div>
              <div className="font-headline text-headline-md text-on-surface tabular-nums mt-gutter-xs truncate">
                {formatINR(optResult.total_cost)} / {formatINR(budget)}
              </div>
              <div className="font-label text-label-sm text-primary mt-gutter-xs font-mono truncate">
                {getAsciiBar(spendPct)} {formatPercent(spendPct, 1)} used
              </div>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg min-w-0 overflow-hidden">
              <div className="font-label text-label-sm text-on-surface-variant uppercase truncate">EAL REDUCTION</div>
              <div className="font-headline text-headline-md text-primary tabular-nums mt-gutter-xs truncate">
                -{formatINR(optResult.estimated_eal_reduction)}
              </div>
              <div className="font-label text-label-sm text-on-surface-variant mt-gutter-xs font-mono truncate">
                {formatPercent(reductionPct, 1)} reduction vs baseline
              </div>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg min-w-0 overflow-hidden">
              <div className="font-label text-label-sm text-on-surface-variant uppercase truncate">ROSI (EST.)</div>
              <div className="font-headline text-headline-md text-secondary tabular-nums mt-gutter-xs truncate">
                {optResult.rosi !== undefined ? `${(optResult.rosi * 100).toFixed(1)}%` : "N/A"}
              </div>
              <div className="font-label text-label-xs text-on-surface-variant mt-gutter-xs font-mono truncate">
                ROSI = (ΔEAL − Cost) / Cost
              </div>
            </div>

            <div
              className={`border rounded-sm p-gutter-lg min-w-0 overflow-hidden ${
                optResult.is_feasible
                  ? "bg-surface-container-low border-outline"
                  : "bg-error-container/30 border-error"
              }`}
            >
              <div
                className={`font-label text-label-sm font-bold truncate ${
                  optResult.is_feasible ? "text-primary" : "text-error"
                }`}
              >
                {optResult.is_feasible ? "SOLVER STATUS: OPTIMAL" : "INFEASIBLE SHORTFALL"}
              </div>
              <div className="font-body text-body-sm text-on-surface mt-gutter-xs line-clamp-2">
                {optResult.is_feasible
                  ? `Recommended portfolio of ${optResult.selected_controls.length} controls maximizes risk reduction within budget.`
                  : optResult.infeasibility_reason ||
                    "Mandatory control constraints exceed the configured annual budget cap."}
              </div>
            </div>
          </section>

          {/* Two Columns: Recommended Controls Table (2/3) + Remediation Queue (1/3) */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg items-start">
            {/* Left 2/3: Selected Controls & Portfolio */}
            <section className="lg:col-span-2 bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col">
              <div className="p-gutter-md border-b border-outline flex items-center justify-between">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">
                    Recommended Controls &amp; Investment Portfolio
                  </h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    {optResult.selected_controls.length} control(s) selected by solver · Total Cost: {formatINR(optResult.total_cost)}
                  </p>
                </div>
                <span className="font-label text-label-xs text-warning border border-warning/40 px-gutter-xs py-0.5 rounded-xs">
                  HUMAN REVIEW REQUIRED
                </span>
              </div>

              {optResult.selected_controls.length === 0 ? (
                <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
                  No controls selected for the current budget. Increase budget cap to select security controls.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse font-label text-label-sm">
                    <thead className="bg-surface-container border-b border-outline text-on-surface-variant uppercase text-label-xs">
                      <tr>
                        <th className="px-gutter-md py-gutter-sm">Control</th>
                        <th className="px-gutter-md py-gutter-sm">Selection</th>
                        <th className="px-gutter-md py-gutter-sm text-right">Cost (INR)</th>
                        <th className="px-gutter-md py-gutter-sm text-right">Effectiveness</th>
                        <th className="px-gutter-md py-gutter-sm text-right">Human Review</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline-variant tabular-nums">
                      {optResult.selected_controls.map((ctrl) => {
                        const isApproved = !!approvedControlIds[ctrl.id];
                        return (
                          <tr key={ctrl.id} className="hover:bg-surface-container/50">
                            <td className="px-gutter-md py-gutter-md">
                              <div className="text-on-surface font-semibold">{ctrl.name}</div>
                              {ctrl.rationale && (
                                <div className="text-[11px] text-on-surface-variant mt-0.5">
                                  {ctrl.rationale.replace(/\$/g, "₹")}
                                </div>
                              )}
                            </td>
                            <td className="px-gutter-md py-gutter-md">
                              <span className="px-gutter-xs py-0.5 rounded-xs bg-primary-container text-on-primary-container border border-primary text-[10px] uppercase font-bold">
                                OPTIMAL
                              </span>
                            </td>
                            <td className="px-gutter-md py-gutter-md text-right text-on-surface font-mono">
                              {formatINR(ctrl.cost)}
                            </td>
                            <td className="px-gutter-md py-gutter-md text-right text-primary font-mono font-bold">
                              {formatPercent(ctrl.effectiveness, 0)}
                            </td>
                            <td className="px-gutter-md py-gutter-md text-right">
                              <button
                                type="button"
                                onClick={() => toggleControlApproval(ctrl.id)}
                                className={`px-gutter-sm py-0.5 rounded-xs text-[10px] font-bold border transition-colors ${
                                  isApproved
                                    ? "bg-primary-container text-on-primary-container border-primary"
                                    : "bg-surface-dim text-on-surface-variant border-outline hover:border-warning hover:text-warning"
                                }`}
                              >
                                {isApproved ? "APPROVED ✓" : "REVIEW ⋯"}
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {/* Right 1/3: Remediation Priority Queue */}
            <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="border-b border-outline-variant pb-gutter-sm flex items-center justify-between">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">Remediation Queue</h2>
                  <p className="font-label text-label-xs text-on-surface-variant">Actionable finding recommendations</p>
                </div>
                <span className="font-label text-label-xs px-gutter-xs py-0.5 rounded-xs bg-secondary-container text-on-secondary-container border border-secondary">
                  {recommendations.length} TASKS
                </span>
              </div>

              {recsLoading ? (
                <div className="py-8 text-center font-label text-label-sm text-on-surface-variant">
                  Loading recommendations...
                </div>
              ) : recsError ? (
                <div className="py-4 text-center font-label text-label-sm text-error">
                  {recsError}
                </div>
              ) : recommendations.length === 0 ? (
                <p className="font-label text-label-sm text-on-surface-variant py-8 text-center">
                  No pending remediation recommendations.
                </p>
              ) : (
                <div className="space-y-gutter-sm max-h-[500px] overflow-y-auto pr-1">
                  {recommendations.map((rec) => {
                    const isCritical = rec.priority === "Critical";
                    const isCompleted = rec.status === "completed" || rec.status === "in_progress";
                    const isAccepted = rec.status === "accepted_risk";

                    return (
                      <div
                        key={rec.id || rec.recommendation_id}
                        className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs flex flex-col gap-gutter-xs font-label text-label-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span
                            className={`font-bold text-label-xs uppercase px-1 py-0.2 rounded-xs border ${
                              isCritical
                                ? "bg-error-container text-on-error-container border-error"
                                : "bg-warning-container text-on-warning-container border-warning"
                            }`}
                          >
                            {rec.priority}
                          </span>
                          <span className="text-primary font-mono text-[11px] font-bold">
                            {rec.risk_reduction_eal ? `-${formatINR(rec.risk_reduction_eal)}` : "—"}
                          </span>
                        </div>

                        <div className="text-on-surface font-semibold text-body-sm mt-0.5">
                          {rec.title || rec.description}
                        </div>

                        <div className="flex flex-wrap items-center gap-gutter-sm text-[10px] text-on-surface-variant font-mono mt-0.5">
                          {rec.cve_id && <span className="text-error font-bold">{rec.cve_id}</span>}
                          {rec.asset_id && <span>Asset: {rec.asset_id}</span>}
                          <span className="capitalize">{rec.action_type}</span>
                        </div>

                        {/* Interactive Status Actions */}
                        <div className="flex items-center justify-between border-t border-outline-variant/60 pt-gutter-xs mt-gutter-xs">
                          <span className="text-[10px] text-on-surface-variant">
                            Status: <strong className="text-on-surface uppercase">{rec.status}</strong>
                          </span>
                          <div className="flex items-center gap-gutter-xs">
                            <button
                              type="button"
                              onClick={() =>
                                void handleStatusChange(
                                  rec.recommendation_id,
                                  isCompleted ? "recommended" : "completed"
                                )
                              }
                              className={`px-1.5 py-0.5 rounded-xs text-[10px] font-bold border transition-colors ${
                                isCompleted
                                  ? "bg-primary-container text-on-primary-container border-primary"
                                  : "bg-surface-container text-on-surface-variant border-outline hover:border-primary hover:text-primary"
                              }`}
                            >
                              {isCompleted ? "COMPLETED ✓" : "APPROVE"}
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void handleStatusChange(
                                  rec.recommendation_id,
                                  isAccepted ? "recommended" : "accepted_risk"
                                )
                              }
                              className={`px-1.5 py-0.5 rounded-xs text-[10px] font-bold border transition-colors ${
                                isAccepted
                                  ? "bg-warning-container text-on-warning-container border-warning"
                                  : "bg-surface-container text-on-surface-variant border-outline hover:border-warning hover:text-warning"
                              }`}
                            >
                              {isAccepted ? "DEFERRED" : "DEFER"}
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          {/* Mathematical & Regulatory Guard Footer */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex items-start gap-gutter-sm font-label text-label-sm">
            <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
            <div className="text-on-surface-variant space-y-0.5">
              <span className="font-bold text-on-surface block">
                Optimizer Solvability &amp; Guard (PRD Section 6)
              </span>
              <p>
                The optimizer executes an integer linear programming (ILP) knapsack solver against control effectiveness and implementation costs. Control interactions follow the standard multiplicative residual risk model.
              </p>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}
