"use client";

import React, { useEffect, useState, useMemo } from "react";
import {
  RefreshCw,
  Info,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { getAssessmentsHistory, AssessmentRecordItem } from "@/lib/api/history";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatDate, formatShortDate } from "@/lib/format";

export default function HistoryPage() {
  const [assessments, setAssessments] = useState<AssessmentRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Selected runs for side-by-side diff (store run IDs)
  const [selectedRunIds, setSelectedRunIds] = useState<number[]>([]);

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        const data = await getAssessmentsHistory();
        if (!ignore) {
          const list = Array.isArray(data) ? data : [];
          setAssessments(list);
          if (list.length >= 2) {
            setSelectedRunIds([list[list.length - 1].id, list[list.length - 2].id]);
          } else if (list.length === 1) {
            setSelectedRunIds([list[0].id]);
          }
          setError(null);
          setLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load assessment history";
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

  const handleRefresh = async () => {
    setLoading(true);
    try {
      const data = await getAssessmentsHistory();
      const list = Array.isArray(data) ? data : [];
      setAssessments(list);
      if (list.length >= 2 && selectedRunIds.length < 2) {
        setSelectedRunIds([list[list.length - 1].id, list[list.length - 2].id]);
      } else if (list.length === 1 && selectedRunIds.length === 0) {
        setSelectedRunIds([list[0].id]);
      }
      setError(null);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load assessment history";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const toggleRunSelection = (id: number) => {
    setSelectedRunIds((prev) => {
      if (prev.includes(id)) {
        return prev.filter((x) => x !== id);
      }
      if (prev.length >= 2) {
        return [prev[1], id];
      }
      return [...prev, id];
    });
  };

  const chartData = useMemo(() => {
    return assessments.map((a) => ({
      name: `RUN-#${a.id}`,
      date: formatShortDate(a.timestamp),
      EAL: a.eal,
      "VaR-95": a.var_95,
      "CVaR-95": a.cvar_95,
    }));
  }, [assessments]);

  // Selected runs for comparison
  const runA = useMemo(() => {
    if (selectedRunIds.length === 0) return null;
    return assessments.find((a) => a.id === selectedRunIds[0]) || null;
  }, [assessments, selectedRunIds]);

  const runB = useMemo(() => {
    if (selectedRunIds.length < 2) return null;
    return assessments.find((a) => a.id === selectedRunIds[1]) || null;
  }, [assessments, selectedRunIds]);

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Action */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Assessment History &amp; Run Diff
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Immutable audit log of Monte Carlo runs with seeds, parameters, and side-by-side run comparison.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRefresh}
          disabled={loading}
          className="inline-flex items-center gap-gutter-sm px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline hover:border-primary text-on-surface font-label text-label-sm transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-primary ${loading ? "animate-spin" : ""}`} />
          <span>$ sync history</span>
        </button>
      </div>

      {loading ? (
        <StateView state="loading" message="Loading historical assessment audit logs..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={handleRefresh} />
      ) : (
        <>
          {/* Assessment Runs Table */}
          <section className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col">
            <div className="p-gutter-md border-b border-outline flex flex-wrap items-center justify-between gap-gutter-md">
              <div>
                <h2 className="font-title text-title-md text-on-surface">Recorded Simulation Runs</h2>
                <p className="font-label text-label-sm text-on-surface-variant">
                  Select any two runs to compare parameter differentials
                </p>
              </div>

              <div className="flex items-center gap-gutter-sm font-label text-label-sm">
                <span className="text-on-surface-variant">
                  Selected for Diff: <strong className="text-primary">{selectedRunIds.length}/2</strong>
                </span>
              </div>
            </div>

            {assessments.length === 0 ? (
              <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
                No historical assessment runs recorded yet. Execute an assessment on the Risk Analysis page.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse font-label text-label-sm tabular-nums">
                  <thead className="bg-surface-container border-b border-outline text-on-surface-variant uppercase text-label-xs">
                    <tr>
                      <th className="px-gutter-md py-gutter-sm w-12 text-center">Diff</th>
                      <th className="px-gutter-md py-gutter-sm">Run ID</th>
                      <th className="px-gutter-md py-gutter-sm">Timestamp</th>
                      <th className="px-gutter-md py-gutter-sm">LEF / Freq</th>
                      <th className="px-gutter-md py-gutter-sm">LM Mean</th>
                      <th className="px-gutter-md py-gutter-sm text-right">EAL (INR)</th>
                      <th className="px-gutter-md py-gutter-sm text-right">VaR 95%</th>
                      <th className="px-gutter-md py-gutter-sm text-right">CVaR 95%</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant">
                    {assessments.map((row) => {
                      const isSelected = selectedRunIds.includes(row.id);
                      return (
                        <tr
                          key={row.id}
                          className={`hover:bg-surface-container/60 transition-colors ${
                            isSelected ? "bg-primary-container/20" : ""
                          }`}
                        >
                          <td className="px-gutter-md py-gutter-md text-center">
                            <input
                              type="checkbox"
                              checked={isSelected}
                              onChange={() => toggleRunSelection(row.id)}
                              className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0 cursor-pointer"
                            />
                          </td>
                          <td className="px-gutter-md py-gutter-md text-primary font-bold">
                            RUN-#{row.id}
                          </td>
                          <td className="px-gutter-md py-gutter-md text-on-surface-variant">
                            {formatDate(row.timestamp)}
                          </td>
                          <td className="px-gutter-md py-gutter-md text-on-surface">
                            {(row.lef * 100).toFixed(1)}% / yr
                          </td>
                          <td className="px-gutter-md py-gutter-md text-on-surface-variant font-mono">
                            {formatINR(row.lm_mean)}
                          </td>
                          <td className="px-gutter-md py-gutter-md text-right text-primary font-bold font-mono">
                            {formatINR(row.eal)}
                          </td>
                          <td className="px-gutter-md py-gutter-md text-right text-warning font-mono">
                            {formatINR(row.var_95)}
                          </td>
                          <td className="px-gutter-md py-gutter-md text-right text-error font-mono">
                            {formatINR(row.cvar_95)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Side-by-Side Run Comparison Section */}
          <section className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg font-label text-label-sm tabular-nums">
            {/* Run A */}
            <div className="bg-surface-container-low border border-primary rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-xs">
                <span className="text-primary font-bold text-title-md">
                  {runA ? `RUN A · RUN-#${runA.id}` : "RUN A · None Selected"}
                </span>
                {runA && (
                  <span className="text-on-surface-variant text-[11px]">
                    {formatDate(runA.timestamp)}
                  </span>
                )}
              </div>

              {runA ? (
                <div className="space-y-gutter-xs pt-gutter-xs">
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Loss Event Freq (LEF):</span>
                    <span className="text-on-surface font-mono">{(runA.lef * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Loss Severity (LM Mean):</span>
                    <span className="text-on-surface font-mono">{formatINR(runA.lm_mean)}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Expected Annual Loss (EAL):</span>
                    <span className="text-primary font-bold font-mono">{formatINR(runA.eal)}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Value-at-Risk (VaR-95%):</span>
                    <span className="text-warning font-mono">{formatINR(runA.var_95)}</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-on-surface-variant">Conditional VaR (CVaR-95%):</span>
                    <span className="text-error font-mono">{formatINR(runA.cvar_95)}</span>
                  </div>
                </div>
              ) : (
                <p className="text-on-surface-variant py-8 text-center">
                  Select a run from the table above to view metrics.
                </p>
              )}
            </div>

            {/* Run B */}
            <div className="bg-surface-container-low border border-secondary rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-xs">
                <span className="text-secondary font-bold text-title-md">
                  {runB ? `RUN B · RUN-#${runB.id}` : "RUN B · None Selected"}
                </span>
                {runB && (
                  <span className="text-on-surface-variant text-[11px]">
                    {formatDate(runB.timestamp)}
                  </span>
                )}
              </div>

              {runB && runA ? (
                <div className="space-y-gutter-xs pt-gutter-xs">
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Loss Event Freq (LEF):</span>
                    <span className="text-on-surface font-mono">
                      {(runB.lef * 100).toFixed(1)}% (
                      {runB.lef - runA.lef >= 0 ? "+" : ""}
                      {((runB.lef - runA.lef) * 100).toFixed(1)}% Δ)
                    </span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Loss Severity (LM Mean):</span>
                    <span className="text-on-surface font-mono">{formatINR(runB.lm_mean)}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Expected Annual Loss (EAL):</span>
                    <span className="text-primary font-bold font-mono">
                      {formatINR(runB.eal)} (
                      {runB.eal - runA.eal >= 0 ? "+" : ""}
                      {formatINR(runB.eal - runA.eal)} Δ)
                    </span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Value-at-Risk (VaR-95%):</span>
                    <span className="text-warning font-mono">
                      {formatINR(runB.var_95)} (
                      {runB.var_95 - runA.var_95 >= 0 ? "+" : ""}
                      {formatINR(runB.var_95 - runA.var_95)} Δ)
                    </span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-on-surface-variant">Conditional VaR (CVaR-95%):</span>
                    <span className="text-error font-mono">
                      {formatINR(runB.cvar_95)} (
                      {runB.cvar_95 - runA.cvar_95 >= 0 ? "+" : ""}
                      {formatINR(runB.cvar_95 - runA.cvar_95)} Δ)
                    </span>
                  </div>
                </div>
              ) : runB ? (
                <div className="space-y-gutter-xs pt-gutter-xs">
                  <div className="flex justify-between py-1 border-b border-outline-variant/40">
                    <span className="text-on-surface-variant">Expected Annual Loss (EAL):</span>
                    <span className="text-primary font-bold font-mono">{formatINR(runB.eal)}</span>
                  </div>
                </div>
              ) : (
                <p className="text-on-surface-variant py-8 text-center">
                  Select a second run from the table to compare differentials.
                </p>
              )}
            </div>
          </section>

          {/* Historical Trajectory Chart */}
          {chartData.length > 1 && (
            <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
                <div>
                  <h2 className="font-title text-title-md text-on-surface">Historical Trajectory</h2>
                  <p className="font-label text-label-sm text-on-surface-variant">
                    EAL, VaR-95%, and CVaR-95% across chronological simulation runs
                  </p>
                </div>
                <span className="font-label text-label-sm text-on-surface-variant">Unit: INR</span>
              </div>

              <div className="h-64 w-full bg-surface-dim border border-outline-variant rounded-xs p-gutter-sm">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 10, right: 20, left: 20, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E2830" />
                    <XAxis
                      dataKey="name"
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
                      formatter={(val: unknown) => [formatINR(Number(val)), ""]}
                    />
                    <Legend wrapperStyle={{ fontFamily: "Spline Sans Mono", fontSize: "11px" }} />
                    <Line type="monotone" dataKey="EAL" stroke="#22C55E" strokeWidth={2} dot={{ r: 4 }} />
                    <Line type="monotone" dataKey="VaR-95" stroke="#F59E0B" strokeWidth={2} dot={{ r: 4 }} />
                    <Line type="monotone" dataKey="CVaR-95" stroke="#F87171" strokeWidth={2} dot={{ r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Audit Notice */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex items-start gap-gutter-sm font-label text-label-sm">
            <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
            <div className="text-on-surface-variant space-y-0.5">
              <span className="font-bold text-on-surface block">Immutable Audit Guarantee (PRD Section 8)</span>
              <p>
                Every simulation execution is written to the persistent audit log with its exact input parameters. Stored runs are read-only and cannot be overwritten.
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
