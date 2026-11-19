"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  TrendingUp,
  Activity,
  Calculator,
  AlertCircle,
  Play,
  RotateCcw,
  Sparkles,
  Layers,
  Info,
  LineChart as LineChartIcon,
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
import { ExecutiveDashboardResponse } from "@/lib/types/api";
import { MetricCard } from "@/components/ui/MetricCard";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatPercent } from "@/lib/format";

export default function RiskAnalysisPage() {
  const [data, setData] = useState<ExecutiveDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Simulation form parameters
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

  const fetchDashboard = useCallback(async () => {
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
    fetchDashboard();
  }, [fetchDashboard]);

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
      setSimSuccessMsg("New Monte Carlo assessment run and persisted successfully!");
      if (result.curve && result.curve.length > 0) {
        setCurveData(result.curve);
      } else {
        await fetchCurve(simLef, simLmMean, simLmStd);
      }
      await fetchDashboard();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Assessment run failed";
      setError(msg);
    } finally {
      setSimulating(false);
    }
  };

  const serviceChartData = React.useMemo(() => {
    if (!data?.risk_by_service) return [];
    return data.risk_by_service.map((s) => ({
      name: s.name,
      allocated_eal: s.allocated_eal,
      asset_count: s.asset_count,
    }));
  }, [data?.risk_by_service]);

  const criticalityChartData = React.useMemo(() => {
    if (!data?.risk_by_criticality) return [];
    return data.risk_by_criticality.map((c) => ({
      criticality: c.criticality,
      allocated_eal: c.allocated_eal,
      asset_count: c.asset_count,
    }));
  }, [data?.risk_by_criticality]);

  const ealValue = data?.metrics.baseline_eal.value || 0;
  const varValue = data?.metrics.var_95?.baseline || 0;
  const cvarValue = data?.metrics.cvar_95?.baseline || 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Quantitative Cyber Risk & Tail Exposure
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Empirical financial loss modeling using Monte Carlo simulation, EAL, VaR-95%, and CVaR-95% (FR-07, FR-10, FR-11).
          </p>
        </div>
      </div>

      {loading ? (
        <StateView state="loading" message="Loading risk quantification models..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchDashboard} />
      ) : (
        <>
          {/* Top Key Metrics */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              title="Expected Annual Loss (EAL)"
              value={formatINR(ealValue)}
              subtitle="Annualized average monetary exposure"
              dataLabel="simulated"
            />
            <MetricCard
              title="Value at Risk (VaR 95%)"
              value={formatINR(varValue)}
              subtitle="Worst-case loss threshold at 95% confidence"
              dataLabel="simulated"
            />
            <MetricCard
              title="Conditional VaR (CVaR 95%)"
              value={formatINR(cvarValue)}
              subtitle="Expected loss severity beyond VaR threshold"
              dataLabel="simulated"
            />
          </div>

          {/* Interactive Monte Carlo Simulation Trigger */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-4 mb-5">
              <div className="flex items-center gap-2">
                <Calculator className="h-5 w-5 text-indigo-500" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Run Custom Monte Carlo Simulation
                </h2>
              </div>
              <span className="text-xs text-slate-500 font-mono">10,000 Iterations</span>
            </div>

            {simSuccessMsg && (
              <div className="mb-4 p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300">
                {simSuccessMsg}
              </div>
            )}

            <form onSubmit={handleRunAssessment} className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Loss Event Frequency (LEF: 0.0 - 1.0)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  value={simLef}
                  onChange={(e) => setSimLef(parseFloat(e.target.value) || 0)}
                  className="w-full px-3 py-2 text-xs rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100 font-mono"
                  required
                />
                <span className="text-[10px] text-slate-400 mt-1 block">
                  Poisson annual probability parameter
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Mean Loss Magnitude (INR)
                </label>
                <input
                  type="number"
                  step="10000"
                  min="1000"
                  value={simLmMean}
                  onChange={(e) => setSimLmMean(parseFloat(e.target.value) || 0)}
                  className="w-full px-3 py-2 text-xs rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100 font-mono"
                  required
                />
                <span className="text-[10px] text-slate-400 mt-1 block">
                  Expected cost per compromise event
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Loss Std Dev (Lognormal σ)
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  max="5"
                  value={simLmStd}
                  onChange={(e) => setSimLmStd(parseFloat(e.target.value) || 0)}
                  className="w-full px-3 py-2 text-xs rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100 font-mono"
                  required
                />
                <span className="text-[10px] text-slate-400 mt-1 block">
                  Fat-tail skewness factor
                </span>
              </div>

              <div className="md:col-span-3 flex justify-end gap-2 pt-2">
                <button
                  type="submit"
                  disabled={simulating}
                  className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white shadow-md disabled:opacity-50 transition-colors"
                >
                  <Play className={`h-3.5 w-3.5 ${simulating ? "animate-spin" : ""}`} />
                  {simulating ? "Simulating 10,000 Draws..." : "Execute Simulation"}
                </button>
              </div>
            </form>
          </div>

          {/* Loss Exceedance Curve (LEC) & Tail Risk LineChart */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4 mb-5">
              <div className="flex items-center gap-2">
                <LineChartIcon className="h-5 w-5 text-indigo-500" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                    Empirical Loss Exceedance Curve (LEC)
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Probability P(Loss ≥ x) of annual cyber losses exceeding threshold x across 10,000 Monte Carlo iterations
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-pink-50 dark:bg-pink-950/40 border border-pink-200 dark:border-pink-800 text-pink-700 dark:text-pink-300">
                  <span className="h-2 w-2 rounded-full bg-pink-500 inline-block" />
                  VaR 95%: {formatINR(varValue)}
                </span>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-700 dark:text-amber-300">
                  <span className="h-2 w-2 rounded-full bg-amber-500 inline-block" />
                  CVaR 95%: {formatINR(cvarValue)}
                </span>
              </div>
            </div>

            {curveLoading ? (
              <div className="h-80 flex items-center justify-center">
                <StateView state="loading" message="Computing loss exceedance distribution..." />
              </div>
            ) : curveData.length > 0 ? (
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={curveData}
                    margin={{ top: 15, right: 30, left: 15, bottom: 25 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                    <XAxis
                      dataKey="loss"
                      type="number"
                      domain={["auto", "auto"]}
                      tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`}
                      tick={{ fontSize: 11 }}
                    />
                    <YAxis
                      dataKey="exceedance_probability"
                      domain={[0, 1]}
                      tickFormatter={(val) => `${(val * 100).toFixed(0)}%`}
                      tick={{ fontSize: 11 }}
                    />
                    <Tooltip
                      formatter={(val: any, name?: any) => [
                        name === "Exceedance Probability"
                          ? `${(Number(val) * 100).toFixed(2)}%`
                          : formatINR(Number(val)),
                        name,
                      ]}
                      labelFormatter={(label: any) => `Loss Threshold: ${formatINR(Number(label))}`}
                    />
                    <Legend verticalAlign="top" height={36} />
                    <Line
                      type="monotone"
                      dataKey="exceedance_probability"
                      stroke="#6366f1"
                      strokeWidth={2.5}
                      dot={false}
                      activeDot={{ r: 5 }}
                      name="Exceedance Probability"
                    />
                    {varValue > 0 && (
                      <ReferenceLine
                        x={varValue}
                        stroke="#ec4899"
                        strokeWidth={2}
                        strokeDasharray="4 4"
                        label={{
                          value: `VaR-95% (${formatINR(varValue)})`,
                          fill: "#ec4899",
                          fontSize: 10,
                          position: "insideTopRight",
                        }}
                      />
                    )}
                    {cvarValue > 0 && (
                      <ReferenceLine
                        x={cvarValue}
                        stroke="#f59e0b"
                        strokeWidth={2}
                        strokeDasharray="4 4"
                        label={{
                          value: `CVaR-95% (${formatINR(cvarValue)})`,
                          fill: "#f59e0b",
                          fontSize: 10,
                          position: "insideTopLeft",
                        }}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-400 py-16 text-center">
                Execute a Monte Carlo simulation above to generate the empirical Loss Exceedance Curve.
              </p>
            )}

            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-500 dark:text-slate-400 flex items-center justify-between">
              <span>X-axis: Financial Loss Threshold (INR) | Y-axis: Annual Exceedance Probability (0% - 100%)</span>
              <span>Reference Markers: 95th Percentile VaR & Tail Conditional Expected Loss (CVaR)</span>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Risk by Service */}
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-indigo-500" />
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Allocated EAL by Business Service
                  </h3>
                </div>
                <span className="text-[11px] text-slate-400">Unit: INR</span>
              </div>

              {serviceChartData.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={serviceChartData} margin={{ top: 10, right: 10, left: 20, bottom: 25 }}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                      <XAxis dataKey="name" angle={-15} textAnchor="end" tick={{ fontSize: 10 }} />
                      <YAxis tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`} tick={{ fontSize: 10 }} />
                      <Tooltip formatter={(val: any) => [formatINR(Number(val)), "Allocated EAL"]} />
                      <Bar dataKey="allocated_eal" fill="#6366f1" radius={[4, 4, 0, 0]} name="Allocated EAL" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-xs text-slate-400 py-12 text-center">No business service allocations available.</p>
              )}
            </div>

            {/* Risk by Criticality Tier */}
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-amber-500" />
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Risk Concentration by Asset Criticality
                  </h3>
                </div>
                <span className="text-[11px] text-slate-400">Exposure Breakdown</span>
              </div>

              {criticalityChartData.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={criticalityChartData} margin={{ top: 10, right: 10, left: 20, bottom: 25 }}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                      <XAxis dataKey="criticality" tick={{ fontSize: 10 }} />
                      <YAxis tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`} tick={{ fontSize: 10 }} />
                      <Tooltip formatter={(val: any) => [formatINR(Number(val)), "Allocated EAL"]} />
                      <Bar dataKey="allocated_eal" fill="#ec4899" radius={[4, 4, 0, 0]} name="Allocated EAL" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-xs text-slate-400 py-12 text-center">No criticality risk records available.</p>
              )}
            </div>
          </div>

          {/* Methodology Formula Card */}
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-start gap-3">
            <Info className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" />
            <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1">
              <p className="font-semibold text-slate-900 dark:text-slate-200">
                Mathematical Quantification Formulation
              </p>
              <p>
                <strong>Expected Annual Loss (EAL):</strong> EAL = LEF × LM, where LEF is annual loss-event frequency and LM is average financial severity.
              </p>
              <p>
                <strong>Tail Risk:</strong> VaR-95% is the 95th percentile annual loss of the Monte Carlo lognormal distribution; CVaR-95% is the conditional expected value of losses in the upper 5% tail.
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
