"use client";

import React, { useState, useCallback, useEffect } from "react";
import {
  Play,
  Flame,
  AlertTriangle,
  ShieldOff,
  Zap,
  Activity,
  Info,
} from "lucide-react";
import {
  runStressTests,
  StressTestResponse,
  StressedScenarioResult,
} from "@/lib/api/scenarios";
import { DataTable, Column } from "@/components/tables/DataTable";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatPercent } from "@/lib/format";

export default function ScenariosPage() {
  const [results, setResults] = useState<StressTestResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Parameter controls
  const [freqMultiplier, setFreqMultiplier] = useState<number>(1.5);
  const [sevMultiplier, setSevMultiplier] = useState<number>(1.2);
  const [controlReduction, setControlReduction] = useState<number>(-25);



  const executeTests = useCallback(async (overrides?: { freq?: number; sev?: number; ctrl?: number }) => {
    setLoading(true);
    setError(null);
    const f = overrides?.freq !== undefined ? overrides.freq : freqMultiplier;
    const s = overrides?.sev !== undefined ? overrides.sev : sevMultiplier;
    const c = overrides?.ctrl !== undefined ? overrides.ctrl : controlReduction;
    try {
      const res = await runStressTests({
        iterations: 10000,
        seed: 42,
        scenarios: [
          { scenario_type: "increased_threat_frequency", frequency_multiplier: f },
          { scenario_type: "reduced_control_effectiveness", effectiveness_multiplier: Math.max(0.1, 1 + c / 100) },
          { scenario_type: "increased_loss_severity", severity_multiplier: s },
          {
            scenario_type: "combined_stress",
            frequency_multiplier: f,
            severity_multiplier: s,
            effectiveness_multiplier: Math.max(0.1, 1 + c / 100),
          },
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
  }, [freqMultiplier, sevMultiplier, controlReduction]);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const res = await runStressTests({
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
        if (!ignore) {
          setResults(res);
        }
      } catch {
        // Initial silent error handled by user clicking run
      }
    }

    void init();

    return () => {
      ignore = true;
    };
  }, []);

  const applyPreset = (preset: "2x_freq" | "half_controls" | "severe_loss" | "combined" | "reset") => {
    let f = 1.0;
    let s = 1.0;
    let c = 0;
    if (preset === "2x_freq") {
      f = 2.0;
      s = 1.0;
      c = 0;
    } else if (preset === "half_controls") {
      f = 1.0;
      s = 1.0;
      c = -50;
    } else if (preset === "severe_loss") {
      f = 1.0;
      s = 1.8;
      c = 0;
    } else if (preset === "combined") {
      f = 2.0;
      s = 1.5;
      c = -50;
    } else if (preset === "reset") {
      f = 1.0;
      s = 1.0;
      c = 0;
    }
    setFreqMultiplier(f);
    setSevMultiplier(s);
    setControlReduction(c);
    executeTests({ freq: f, sev: s, ctrl: c });
  };

  const columns: Column<StressedScenarioResult>[] = [
    {
      key: "name",
      header: "Stress Condition",
      sortable: true,
      render: (row) => (
        <div>
          <div className="font-bold text-on-surface">{row.name}</div>
          <div className="text-[11px] text-on-surface-variant font-label">{row.description}</div>
        </div>
      ),
    },
    {
      key: "stressed_metrics.eal",
      header: "Stressed EAL (INR)",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-label tabular-nums font-bold text-on-surface">
          {formatINR(row.stressed_metrics.eal)}
        </span>
      ),
    },
    {
      key: "stressed_metrics.var_95",
      header: "Stressed VaR-95%",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-label tabular-nums text-on-surface-variant">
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
          <span className="font-label tabular-nums font-bold text-error">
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
          <span className="px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border bg-error-container text-on-error-container border-error font-bold">
            +{formatPercent(pct, 1)}
          </span>
        );
      },
    },
  ];

  // Compute Tornado deltas
  const controlFailureDelta = results?.scenarios.find((s) => s.scenario_type === "reduced_control_effectiveness")?.absolute_changes.delta_eal ?? 0;
  const freqDelta = results?.scenarios.find((s) => s.scenario_type === "increased_threat_frequency")?.absolute_changes.delta_eal ?? 0;
  const severityDelta = results?.scenarios.find((s) => s.scenario_type === "increased_loss_severity")?.absolute_changes.delta_eal ?? 0;
  const maxDelta = Math.max(1, controlFailureDelta, freqDelta, severityDelta);

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Action */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">Scenarios &amp; Stress Tests</h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Perturb threat frequency, loss magnitude, and control effectiveness to test tail resilience.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void executeTests()}
          disabled={loading}
          className="inline-flex items-center gap-gutter-xs px-gutter-lg py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-lg border border-primary hover:bg-on-primary-container disabled:opacity-50 transition-colors"
        >
          <Play className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          <span>{loading ? "$ simulating suite..." : "$ run stress test"}</span>
        </button>
      </div>

      {/* Parameter Builder & Tornado Sensitivity Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg items-stretch">
        {/* Scenario Parameter Builder (2 cols) */}
        <section className="lg:col-span-2 bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-md">
          <div>
            <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-md">
              <h2 className="font-title text-title-md text-on-surface">Scenario Parameter Builder</h2>
              <span className="font-label text-label-sm text-secondary">FAIR DISTRIBUTION PERTURBATION</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg font-label text-label-sm">
              {/* Frequency Multiplier */}
              <label className="flex flex-col gap-gutter-xs">
                <span className="flex justify-between">
                  <span className="text-on-surface-variant">Attack Frequency</span>
                  <span className="text-warning font-bold tabular-nums">{freqMultiplier.toFixed(2)}x</span>
                </span>
                <input
                  type="range"
                  min="0.5"
                  max="3.0"
                  step="0.1"
                  value={freqMultiplier}
                  onChange={(e) => setFreqMultiplier(parseFloat(e.target.value))}
                  className="accent-primary cursor-pointer"
                />
                <span className="text-[10px] text-on-surface-variant">Poisson arrival rate multiplier</span>
              </label>

              {/* Loss Magnitude Multiplier */}
              <label className="flex flex-col gap-gutter-xs">
                <span className="flex justify-between">
                  <span className="text-on-surface-variant">Loss Magnitude</span>
                  <span className="text-on-surface font-bold tabular-nums">{sevMultiplier.toFixed(2)}x</span>
                </span>
                <input
                  type="range"
                  min="0.5"
                  max="3.0"
                  step="0.1"
                  value={sevMultiplier}
                  onChange={(e) => setSevMultiplier(parseFloat(e.target.value))}
                  className="accent-primary cursor-pointer"
                />
                <span className="text-[10px] text-on-surface-variant">Cost per compromise inflation factor</span>
              </label>

              {/* Control Effectiveness */}
              <label className="flex flex-col gap-gutter-xs">
                <span className="flex justify-between">
                  <span className="text-on-surface-variant">Control Efficacy</span>
                  <span className={`font-bold tabular-nums ${controlReduction < 0 ? "text-error" : "text-primary"}`}>
                    {controlReduction > 0 ? `+${controlReduction}%` : `${controlReduction}%`}
                  </span>
                </span>
                <input
                  type="range"
                  min="-50"
                  max="50"
                  step="5"
                  value={controlReduction}
                  onChange={(e) => setControlReduction(parseInt(e.target.value))}
                  className="accent-primary cursor-pointer"
                />
                <span className="text-[10px] text-on-surface-variant">Degradation or hardening delta</span>
              </label>
            </div>
          </div>

          {/* Stress Presets Buttons */}
          <div className="flex flex-wrap items-center gap-gutter-sm pt-gutter-md border-t border-outline-variant font-label text-label-sm">
            <span className="text-on-surface-variant">Stress Presets:</span>
            <button
              type="button"
              onClick={() => applyPreset("2x_freq")}
              className="px-gutter-sm py-gutter-xs rounded-xs bg-warning-container text-on-warning-container border border-warning hover:bg-warning-container/80 transition-colors"
            >
              2x Attack Frequency
            </button>
            <button
              type="button"
              onClick={() => applyPreset("half_controls")}
              className="px-gutter-sm py-gutter-xs rounded-xs bg-error-container text-on-error-container border border-error hover:bg-error-container/80 transition-colors"
            >
              -50% Control Efficacy
            </button>
            <button
              type="button"
              onClick={() => applyPreset("severe_loss")}
              className="px-gutter-sm py-gutter-xs rounded-xs bg-secondary-container text-on-secondary-container border border-secondary hover:bg-secondary-container/80 transition-colors"
            >
              1.8x Severe Loss
            </button>
            <button
              type="button"
              onClick={() => applyPreset("combined")}
              className="px-gutter-sm py-gutter-xs rounded-xs bg-surface-container text-on-surface border border-outline hover:border-primary transition-colors"
            >
              Combined Adverse
            </button>
            <button
              type="button"
              onClick={() => applyPreset("reset")}
              className="px-gutter-sm py-gutter-xs rounded-xs bg-surface-dim text-on-surface-variant border border-outline hover:text-on-surface transition-colors"
            >
              Reset Baseline
            </button>
          </div>
        </section>

        {/* Stress Sensitivity (Tornado) (1 col) */}
        <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-sm">
          <div>
            <div className="border-b border-outline-variant pb-gutter-sm mb-gutter-xs">
              <h2 className="font-title text-title-md text-on-surface">Stress Sensitivity (Tornado)</h2>
              <p className="font-label text-label-sm text-on-surface-variant">Delta EAL (INR) per stress condition</p>
            </div>

            <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-md flex flex-col gap-gutter-sm font-label text-label-sm tabular-nums mt-gutter-sm">
              <div>
                <div className="flex justify-between">
                  <span>-50% Controls</span>
                  <span className="text-error font-bold">+{formatINR(controlFailureDelta)}</span>
                </div>
                <div className="w-full bg-surface-container h-2.5 rounded-xs mt-gutter-xs overflow-hidden">
                  <div
                    className="bg-error h-2.5 transition-all"
                    style={{ width: `${Math.min(100, Math.max(10, (controlFailureDelta / maxDelta) * 100))}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between">
                  <span>2x Frequency</span>
                  <span className="text-warning font-bold">+{formatINR(freqDelta)}</span>
                </div>
                <div className="w-full bg-surface-container h-2.5 rounded-xs mt-gutter-xs overflow-hidden">
                  <div
                    className="bg-warning h-2.5 transition-all"
                    style={{ width: `${Math.min(100, Math.max(10, (freqDelta / maxDelta) * 100))}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between">
                  <span>1.8x Loss Severity</span>
                  <span className="text-secondary font-bold">+{formatINR(severityDelta)}</span>
                </div>
                <div className="w-full bg-surface-container h-2.5 rounded-xs mt-gutter-xs overflow-hidden">
                  <div
                    className="bg-secondary h-2.5 transition-all"
                    style={{ width: `${Math.min(100, Math.max(10, (severityDelta / maxDelta) * 100))}%` }}
                  />
                </div>
              </div>
            </div>
          </div>

          <p className="font-body text-body-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
            Summary: Control degradation creates the largest tail-loss swing, followed by threat frequency surges.
          </p>
        </section>
      </div>

      {/* Preset Condition Explanations Strip */}
      <section aria-label="Stress Presets Overview" className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-gutter-md">
        <div className="p-gutter-md rounded-sm border border-outline bg-surface-container-low font-label text-label-sm">
          <div className="flex items-center gap-1.5 font-bold text-on-surface mb-1">
            <Flame className="h-4 w-4 text-warning" />
            2x Threat Rate
          </div>
          <p className="text-[11px] text-on-surface-variant font-body">Doubles annual frequency of compromise events.</p>
        </div>

        <div className="p-gutter-md rounded-sm border border-outline bg-surface-container-low font-label text-label-sm">
          <div className="flex items-center gap-1.5 font-bold text-on-surface mb-1">
            <ShieldOff className="h-4 w-4 text-error" />
            -50% Control Efficacy
          </div>
          <p className="text-[11px] text-on-surface-variant font-body">Halves risk mitigation power of installed controls.</p>
        </div>

        <div className="p-gutter-md rounded-sm border border-outline bg-surface-container-low font-label text-label-sm">
          <div className="flex items-center gap-1.5 font-bold text-on-surface mb-1">
            <AlertTriangle className="h-4 w-4 text-secondary" />
            1.5x Loss Severity
          </div>
          <p className="text-[11px] text-on-surface-variant font-body">50% higher cost per compromise incident.</p>
        </div>

        <div className="p-gutter-md rounded-sm border border-outline bg-surface-container-low font-label text-label-sm">
          <div className="flex items-center gap-1.5 font-bold text-on-surface mb-1">
            <Zap className="h-4 w-4 text-tertiary" />
            Combined Adverse
          </div>
          <p className="text-[11px] text-on-surface-variant font-body">Simultaneous frequency, severity &amp; control shock.</p>
        </div>

        <div className="p-gutter-md rounded-sm border border-outline bg-surface-container-low font-label text-label-sm">
          <div className="flex items-center gap-1.5 font-bold text-on-surface mb-1">
            <Activity className="h-4 w-4 text-error" />
            Control Outage
          </div>
          <p className="text-[11px] text-on-surface-variant font-body">Zero control mitigation baseline comparison.</p>
        </div>
      </section>

      {/* Main Results Table */}
      {loading ? (
        <StateView state="loading" message="Executing 50,000 Monte Carlo draws across 5 stress scenarios..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={executeTests} />
      ) : results ? (
        <div className="flex flex-col gap-gutter-lg">
          {/* Summary Row */}
          <section aria-label="Stress Suite Key Indicators" className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-lg">
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs">
              <span className="font-label text-label-sm text-on-surface-variant uppercase">BASELINE EAL</span>
              <span className="font-display text-display-lg text-primary tabular-nums">
                {formatINR(results.baseline_metrics.eal)}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
                Current operational baseline condition
              </span>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs">
              <span className="font-label text-label-sm text-on-surface-variant uppercase">MAX STRESSED INCREASE</span>
              <span className="font-display text-display-lg text-error tabular-nums">
                +{formatINR(results.summary.max_eal_increase)}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
                Worst-case delta above baseline
              </span>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs">
              <span className="font-label text-label-sm text-on-surface-variant uppercase">WORST CASE SCENARIO</span>
              <span className="font-headline text-headline-lg text-warning uppercase truncate">
                {results.summary.worst_case_scenario?.scenario_type.replace(/_/g, " ") || "AWAITING ASSESSMENT"}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
                Most severe catastrophic financial impact
              </span>
            </div>
          </section>

          {/* Baseline vs Scenario Comparison Table */}
          <section className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col justify-between">
            <div className="px-gutter-lg py-gutter-md border-b border-outline flex items-center justify-between">
              <div>
                <h2 className="font-title text-title-md text-on-surface">Baseline vs Scenario Comparison (INR)</h2>
                <p className="font-label text-label-sm text-on-surface-variant">Simulated under adverse distribution shocks</p>
              </div>
              <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant">
                SIMULATED
              </span>
            </div>

            {results.scenarios && results.scenarios.length > 0 ? (
              <DataTable
                data={results.scenarios}
                columns={columns}
                keyExtractor={(row) => row.scenario_type}
                pageSize={10}
                caption="Stress testing scenario evaluation"
              />
            ) : (
              <div className="p-gutter-xl text-center flex flex-col items-center justify-center gap-gutter-sm font-label py-12">
                <div className="text-warning font-bold text-label-lg">
                  [ STATE · AWAITING ASSESSMENT ]
                </div>
                <p className="text-on-surface-variant font-body text-body-sm max-w-lg">
                  No active assessment found in database. Calculations have been reset to ₹0 or an assessment has not yet been executed. Run Monte Carlo simulation in Risk Analysis first to establish baseline financial exposure.
                </p>
                <a
                  href="/risk-analysis"
                  className="mt-gutter-xs inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-xs bg-primary text-on-primary font-bold text-label-sm hover:bg-primary/90 transition-colors"
                >
                  <span>$ open risk analysis</span>
                </a>
              </div>
            )}
          </section>

          {/* Methodology Card */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex items-start gap-gutter-sm font-label text-label-sm">
            <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
            <div className="text-on-surface-variant space-y-0.5">
              <span className="font-bold text-on-surface block">Stress Testing Methodology (PRD Section 5.8)</span>
              <p>
                Stress tests systematically perturb underlying probability distributions (Poisson rate and lognormal parameterization) to expose tail risk vulnerabilities and test capital reserves under extreme conditions without modifying database state.
              </p>
            </div>
          </div>
        </div>
      ) : (
        <StateView
          state="empty"
          title="No stress test results yet"
          message="Click '$ run stress test' above to evaluate standard adverse scenarios."
        />
      )}
    </div>
  );
}
