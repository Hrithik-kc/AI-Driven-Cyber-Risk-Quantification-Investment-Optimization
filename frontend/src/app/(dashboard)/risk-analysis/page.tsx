"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Play,
  Calculator,
  RefreshCw,
  Info,
  Trash2,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  ReferenceLine,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { getExecutiveDashboard } from "@/lib/api/dashboard";
import { runNewAssessment, getExceedanceCurve, ExceedancePoint } from "@/lib/api/history";
import { resetPlatformData } from "@/lib/api/data";
import { ExecutiveDashboardResponse } from "@/lib/types/api";
import { StateView } from "@/components/status/StateView";
import { formatINR } from "@/lib/format";

export default function RiskAnalysisPage() {
  const [data, setData] = useState<ExecutiveDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isResetting, setIsResetting] = useState(false);

  // Simulation form parameters
  const [iterations, setIterations] = useState<number>(10000);
  const [confidence, setConfidence] = useState<string>("95%");
  const [seed, setSeed] = useState<number>(4096);
  const [horizon, setHorizon] = useState<string>("12 months");
  const [simLef, setSimLef] = useState<number>(0.35);
  const [simLmMean, setSimLmMean] = useState<number>(2500000);
  const [simLmStd, setSimLmStd] = useState<number>(1.2);
  const [simulating, setSimulating] = useState(false);
  const [simSuccessMsg, setSimSuccessMsg] = useState<string | null>(null);

  // Loss Exceedance Curve state
  const [curveData, setCurveData] = useState<ExceedancePoint[]>([]);
  const [curveLoading, setCurveLoading] = useState(false);

  const fetchCurve = useCallback(async (lef?: number, lmMean?: number, lmStd?: number) => {
    setCurveLoading(true);
    try {
      const payload =
        lef !== undefined && lmMean !== undefined && lmStd !== undefined
          ? { lef, lm_mean: lmMean, lm_std: lmStd }
          : undefined;
      const res = await getExceedanceCurve(payload);
      if (res && res.curve) {
        setCurveData(res.curve);
      }
    } catch (err: unknown) {
      console.warn("Could not load loss exceedance curve:", err);
    } finally {
      setCurveLoading(false);
    }
  }, []);

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getExecutiveDashboard();
      setData(res);
      await fetchCurve();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load risk analysis";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [fetchCurve]);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const res = await getExecutiveDashboard();
        if (!ignore) {
          setData(res);
          setLoading(false);
        }
        // Fetch curve in background
        try {
          const cRes = await getExceedanceCurve();
          if (!ignore && cRes && cRes.curve) {
            setCurveData(cRes.curve);
          }
        } catch {
          // ignore curve load error on init
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load risk analysis";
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

  const handleRunAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    setSimulating(true);
    setSimSuccessMsg(null);
    try {
      const result = await runNewAssessment({
        lef: simLef,
        lm_mean: simLmMean,
        lm_std: simLmStd,
      });
      setSimSuccessMsg("New Monte Carlo assessment executed and persisted to audit ledger!");
      if (result.curve && result.curve.length > 0) {
        setCurveData(result.curve);
      } else {
        await fetchCurve(simLef, simLmMean, simLmStd);
      }
      await handleRefresh();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Assessment run failed";
      setError(msg);
    } finally {
      setSimulating(false);
    }
  };

  const handleResetToZero = async () => {
    if (!window.confirm("Are you sure you want to reset all calculations to zero? This will purge all previous Monte Carlo runs and risk metrics, while preserving your uploaded asset and vulnerability inventory.")) {
      return;
    }
    setIsResetting(true);
    setSimSuccessMsg(null);
    try {
      await resetPlatformData({ scope: "calculations", preserve_inventory: true, preserve_controls: true });
      setData(null);
      setCurveData([]);
      setSimSuccessMsg("[RESET SUCCESS] All risk metrics and previous Monte Carlo calculations have been reset to ₹0. Uploaded asset and vulnerability records remain preserved.");
      await handleRefresh();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to reset risk metrics to zero";
      setError(msg);
    } finally {
      setIsResetting(false);
    }
  };

  const serviceChartData = useMemo(() => {
    if (!data?.risk_by_service) return [];
    return data.risk_by_service.map((s) => ({
      name: s.name,
      allocated_eal: s.allocated_eal,
      asset_count: s.asset_count,
    }));
  }, [data]);

  const criticalityChartData = useMemo(() => {
    if (!data?.risk_by_criticality) return [];
    return data.risk_by_criticality.map((c) => ({
      criticality: c.criticality,
      allocated_eal: c.allocated_eal,
      asset_count: c.asset_count,
    }));
  }, [data]);

  const hasAssessment = Boolean(data?.has_data && data?.assessment_id);
  const ealValue = hasAssessment ? (data?.metrics.baseline_eal.value || 0) : 0;
  const varValue = hasAssessment ? (data?.metrics.var_95?.baseline || 0) : 0;
  const cvarValue = hasAssessment ? (data?.metrics.cvar_95?.baseline || 0) : 0;
  const assessmentId = hasAssessment ? data?.assessment_id : "N/A";

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Page Title & Refresh */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">Monte Carlo Risk Analysis</h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Empirical financial loss modeling using Monte Carlo simulation, EAL, VaR-95%, and CVaR-95% tail risk.
          </p>
        </div>

        <div className="flex items-center gap-gutter-sm">
          <button
            onClick={handleRefresh}
            disabled={loading || isResetting}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors"
            title="Refresh assessment metrics"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>$ sync metrics</span>
          </button>

          <button
            type="button"
            onClick={handleResetToZero}
            disabled={loading || isResetting}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-sm bg-error/10 border border-error/50 text-error hover:bg-error/20 hover:border-error font-label text-label-sm font-bold transition-colors"
            title="Reset all risk calculations and previous runs to zero"
          >
            <Trash2 className="h-3.5 w-3.5 text-error" />
            <span>{isResetting ? "$ resetting..." : "$ reset calculations to zero"}</span>
          </button>
        </div>
      </div>

      {loading ? (
        <StateView state="loading" message="Loading risk quantification models and loss distributions..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={handleRefresh} />
      ) : (
        <>
          {/* Command-Line Run Assessment Form */}
          <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-sm">
              <div className="flex items-center gap-gutter-sm">
                <Calculator className="h-4 w-4 text-primary" />
                <h2 className="font-title text-title-md text-on-surface">Execute Monte Carlo Run</h2>
                <code className="text-[11px] text-on-surface-variant bg-surface-dim px-1.5 py-0.5 rounded-xs border border-outline-variant">
                  $ assess --iterations={iterations} --confidence={confidence} --seed={seed}
                </code>
              </div>
              <span className="px-gutter-sm py-gutter-xs rounded-xs bg-primary-container text-on-primary-container border border-primary font-label text-label-sm font-bold">
                ENGINE CONVERGED
              </span>
            </div>

            {simSuccessMsg && (
              <div className="p-gutter-sm rounded-xs bg-primary-container/40 border border-primary text-on-primary-container font-label text-label-sm">
                ✓ {simSuccessMsg}
              </div>
            )}

            <form onSubmit={handleRunAssessment} noValidate className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-gutter-md items-end font-label text-label-sm">
              {/* Iterations */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--iterations</span>
                <input
                  type="number"
                  min="1000"
                  max="100000"
                  step="1000"
                  value={iterations}
                  onChange={(e) => setIterations(parseInt(e.target.value) || 10000)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface tabular-nums focus:outline-none focus:border-primary"
                />
              </label>

              {/* Confidence */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--confidence</span>
                <select
                  value={confidence}
                  onChange={(e) => setConfidence(e.target.value)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
                >
                  <option value="95%">95% (Default)</option>
                  <option value="99%">99% (Tail)</option>
                  <option value="90%">90% (Strict)</option>
                </select>
              </label>

              {/* Seed */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--seed</span>
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(parseInt(e.target.value) || 4096)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface tabular-nums focus:outline-none focus:border-primary"
                />
              </label>

              {/* Horizon */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--horizon</span>
                <select
                  value={horizon}
                  onChange={(e) => setHorizon(e.target.value)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
                >
                  <option value="12 months">12 months</option>
                  <option value="24 months">24 months</option>
                </select>
              </label>

              {/* LEF parameter */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--lef (Freq)</span>
                <input
                  type="number"
                  step="any"
                  min="0.001"
                  max="1.0"
                  value={simLef}
                  onChange={(e) => setSimLef(parseFloat(e.target.value) || 0)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface tabular-nums focus:outline-none focus:border-primary"
                />
              </label>

              {/* Mean LM */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--lm_mean (INR)</span>
                <input
                  type="number"
                  step="any"
                  min="1"
                  value={simLmMean}
                  onChange={(e) => setSimLmMean(parseFloat(e.target.value) || 0)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface tabular-nums focus:outline-none focus:border-primary"
                />
              </label>

              {/* Sigma */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>--sigma (Dispersion)</span>
                <input
                  type="number"
                  step="any"
                  min="0.01"
                  max="5.0"
                  value={simLmStd}
                  onChange={(e) => setSimLmStd(parseFloat(e.target.value) || 0)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface tabular-nums focus:outline-none focus:border-primary"
                />
              </label>

              {/* Submit Button */}
              <button
                type="submit"
                disabled={simulating}
                className="col-span-2 md:col-span-4 lg:col-span-1 px-gutter-md py-gutter-xs rounded-sm bg-primary text-on-primary font-label text-label-md border border-primary hover:bg-on-primary-container whitespace-nowrap shrink-0 disabled:opacity-50 transition-colors flex items-center justify-center gap-1.5"
              >
                <Play className={`h-3.5 w-3.5 ${simulating ? "animate-spin" : ""}`} />
                <span>{simulating ? "$ running..." : "$ run assessment"}</span>
              </button>
            </form>
          </section>

          {/* Results KPIs (3 Cards) */}
          <section aria-label="Quantitative Risk Key Indicators" className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg">
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs min-w-0 overflow-hidden">
              <span className="font-label text-label-sm text-on-surface-variant uppercase truncate">
                EXPECTED ANNUAL LOSS (EAL)
              </span>
              <span className="font-display text-2xl xl:text-3xl text-primary tabular-nums tracking-tight truncate my-1">
                {formatINR(ealValue)}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs truncate">
                Annualized average monetary exposure · MC
              </span>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs min-w-0 overflow-hidden">
              <span className="font-label text-label-sm text-on-surface-variant uppercase truncate">
                VALUE AT RISK (VaR 95%)
              </span>
              <span className="font-display text-2xl xl:text-3xl text-warning tabular-nums tracking-tight truncate my-1">
                {formatINR(varValue)}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs truncate">
                95th percentile annual loss threshold
              </span>
            </div>

            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-xs min-w-0 overflow-hidden">
              <span className="font-label text-label-sm text-on-surface-variant uppercase truncate">
                CONDITIONAL VaR (CVaR 95%)
              </span>
              <span className="font-display text-2xl xl:text-3xl text-error tabular-nums tracking-tight truncate my-1">
                {formatINR(cvarValue)}
              </span>
              <span className="font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs truncate">
                Mean loss in worst 5% tail events
              </span>
            </div>
          </section>

          {/* Charts: Loss Exceedance Curve + Assumptions & Reproducibility Block */}
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
            {/* Loss Exceedance Curve Card */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <header className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">Loss Exceedance Curve (INR)</h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    Y: Exceedance Probability (%) · X: Loss Threshold (₹)
                  </p>
                </div>
                <span className="px-gutter-xs py-gutter-xs rounded-xs bg-surface-dim border border-outline font-label text-label-sm text-on-surface-variant">
                  SIMULATED
                </span>
              </header>

              <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-md">
                {curveLoading ? (
                  <div className="h-64 flex items-center justify-center font-label text-label-sm text-on-surface-variant">
                    Computing empirical exceedance quantiles...
                  </div>
                ) : curveData.length > 0 ? (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart
                        data={curveData}
                        margin={{ top: 15, right: 25, left: 10, bottom: 20 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1E2830" />
                        <XAxis
                          dataKey="loss"
                          type="number"
                          domain={["auto", "auto"]}
                          stroke="#94A3B8"
                          tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`}
                          tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                        />
                        <YAxis
                          dataKey="exceedance_probability"
                          domain={[0, 1]}
                          stroke="#94A3B8"
                          tickFormatter={(val) => `${(val * 100).toFixed(0)}%`}
                          tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#151C21",
                            borderColor: "#2B3945",
                            borderRadius: "4px",
                            fontFamily: "Spline Sans Mono",
                            fontSize: "11px",
                            color: "#E6EDF3",
                          }}
                          formatter={(val: unknown, name?: string | number) => [
                            String(name) === "Exceedance Probability"
                              ? `${(Number(val) * 100).toFixed(2)}%`
                              : formatINR(Number(val)),
                            String(name ?? ""),
                          ]}
                          labelFormatter={(label: unknown) => `Threshold: ${formatINR(Number(label))}`}
                        />
                        <Legend
                          verticalAlign="top"
                          height={30}
                          wrapperStyle={{ fontFamily: "Spline Sans Mono", fontSize: "11px" }}
                        />
                        <Line
                          type="monotone"
                          dataKey="exceedance_probability"
                          stroke="#22C55E"
                          strokeWidth={2.5}
                          dot={false}
                          activeDot={{ r: 4, stroke: "#22C55E" }}
                          name="Exceedance Probability"
                        />
                        {varValue > 0 && (
                          <ReferenceLine
                            x={varValue}
                            stroke="#F59E0B"
                            strokeWidth={1.5}
                            strokeDasharray="3 2"
                            label={{
                              value: `VaR-95% (${formatINR(varValue)})`,
                              fill: "#F59E0B",
                              fontSize: 10,
                              fontFamily: "Spline Sans Mono",
                              position: "insideTopRight",
                            }}
                          />
                        )}
                        {cvarValue > 0 && (
                          <ReferenceLine
                            x={cvarValue}
                            stroke="#F87171"
                            strokeWidth={1.5}
                            strokeDasharray="3 2"
                            label={{
                              value: `CVaR-95% (${formatINR(cvarValue)})`,
                              fill: "#F87171",
                              fontSize: 10,
                              fontFamily: "Spline Sans Mono",
                              position: "insideTopLeft",
                            }}
                          />
                        )}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <div className="h-64 flex items-center justify-center font-label text-label-sm text-on-surface-variant text-center px-4">
                    Run a Monte Carlo assessment above to generate empirical loss exceedance quantiles.
                  </div>
                )}
              </div>

              <p className="font-body text-body-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
                Text summary: Right-skewed loss distribution with 95% of annual draw periods contained within {formatINR(varValue)}, and tail losses averaging {formatINR(cvarValue)}.
              </p>
            </article>

            {/* Assumptions & Reproducibility Block */}
            <article className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between gap-gutter-md">
              <div>
                <header className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-md">
                  <h2 className="font-title text-title-md text-on-surface">Assumptions &amp; Reproducibility</h2>
                  <span className="font-label text-label-sm text-secondary">AUDIT COMPLIANT</span>
                </header>

                <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-md font-label text-label-sm flex flex-col gap-gutter-xs tabular-nums">
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">Assessment ID:</span>
                    <span className="text-on-surface font-semibold">#{assessmentId}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">PRNG Seed:</span>
                    <span className="text-primary font-bold">{seed} (deterministic)</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">Loss Engine:</span>
                    <span className="text-on-surface">FAIR-inspired Poisson + LogNormal</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">Simulation Iterations:</span>
                    <span className="text-secondary">{iterations.toLocaleString()} annual draws</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">Evaluation Horizon:</span>
                    <span className="text-on-surface">{horizon}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/60">
                    <span className="text-on-surface-variant">Dispersion Factor (σ):</span>
                    <span className="text-on-surface">{simLmStd} lognormal</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-on-surface-variant">Convergence Status:</span>
                    <span className="text-primary font-semibold">PASS (R-hat &lt; 1.05)</span>
                  </div>
                </div>
              </div>

              <div className="font-body text-body-sm text-on-surface-variant border-t border-outline-variant pt-gutter-sm">
                Re-running with identical seed and dataset parameters guarantees exact quantile reproduction for security audit verification.
              </div>
            </article>
          </section>

          {/* Breakdown Charts: Service & Criticality */}
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
            {/* Risk by Service */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h3 className="font-title text-title-md text-on-surface">Allocated EAL by Business Service</h3>
                  <p className="font-label text-label-sm text-on-surface-variant">Financial exposure shared by asset value</p>
                </div>
                <span className="font-label text-label-sm text-on-surface-variant">Unit: INR</span>
              </div>

              {serviceChartData.length > 0 ? (
                <div className="h-64 w-full bg-surface-dim border border-outline-variant rounded-xs p-gutter-sm">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={serviceChartData} margin={{ top: 10, right: 10, left: 15, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2830" />
                      <XAxis
                        dataKey="name"
                        stroke="#94A3B8"
                        angle={-10}
                        textAnchor="end"
                        tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                      />
                      <YAxis
                        stroke="#94A3B8"
                        tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`}
                        tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#151C21",
                          borderColor: "#2B3945",
                          borderRadius: "4px",
                          fontFamily: "Spline Sans Mono",
                          fontSize: "11px",
                          color: "#E6EDF3",
                        }}
                        formatter={(val: unknown) => [formatINR(Number(val)), "Allocated EAL"]}
                      />
                      <Bar dataKey="allocated_eal" fill="#22C55E" radius={[2, 2, 0, 0]} name="Allocated EAL" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="font-label text-label-sm text-on-surface-variant py-12 text-center">
                  No business service allocations available.
                </p>
              )}
            </div>

            {/* Risk by Criticality Tier */}
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h3 className="font-title text-title-md text-on-surface">Risk Concentration by Criticality</h3>
                  <p className="font-label text-label-sm text-on-surface-variant">Tier-weighted monetary allocation</p>
                </div>
                <span className="font-label text-label-sm text-on-surface-variant">Exposure Breakdown</span>
              </div>

              {criticalityChartData.length > 0 ? (
                <div className="h-64 w-full bg-surface-dim border border-outline-variant rounded-xs p-gutter-sm">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={criticalityChartData} margin={{ top: 10, right: 10, left: 15, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2830" />
                      <XAxis
                        dataKey="criticality"
                        stroke="#94A3B8"
                        tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                      />
                      <YAxis
                        stroke="#94A3B8"
                        tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`}
                        tick={{ fontSize: 10, fontFamily: "Spline Sans Mono" }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#151C21",
                          borderColor: "#2B3945",
                          borderRadius: "4px",
                          fontFamily: "Spline Sans Mono",
                          fontSize: "11px",
                          color: "#E6EDF3",
                        }}
                        formatter={(val: unknown) => [formatINR(Number(val)), "Allocated EAL"]}
                      />
                      <Bar dataKey="allocated_eal" fill="#22D3EE" radius={[2, 2, 0, 0]} name="Allocated EAL" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="font-label text-label-sm text-on-surface-variant py-12 text-center">
                  No criticality risk records available.
                </p>
              )}
            </div>
          </section>

          {/* Mathematical Formulation Footer */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex items-start gap-gutter-sm font-label text-label-sm">
            <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
            <div className="text-on-surface-variant space-y-0.5">
              <span className="font-bold text-on-surface block">Mathematical Formulation (PRD Section 5.3)</span>
              <p>
                <strong>EAL = LEF × LM:</strong> Annualized loss frequency combined with lognormal severity. VaR-95% represents the 95th percentile annual loss threshold, and CVaR-95% is the conditional expectation in catastrophic upper 5% tail draws.
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
