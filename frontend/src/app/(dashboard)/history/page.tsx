"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  History,
  TrendingUp,
  Activity,
  Calendar,
  RefreshCw,
  Coins,
  Sparkles,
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
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { StateView } from "@/components/status/StateView";
import { formatINR, formatDate, formatShortDate } from "@/lib/format";

export default function HistoryPage() {
  const [assessments, setAssessments] = useState<AssessmentRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getAssessmentsHistory();
      setAssessments(Array.isArray(data) ? data : []);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load assessment history";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const safeAssessments = useMemo(() => (Array.isArray(assessments) ? assessments : []), [assessments]);
  const latestAssessment = safeAssessments.length > 0 ? safeAssessments[safeAssessments.length - 1] : undefined;

  const maxEal = useMemo(() => {
    if (safeAssessments.length === 0) return 0;
    return Math.max(...safeAssessments.map((a) => a.eal));
  }, [safeAssessments]);

  const chartData = useMemo(() => {
    return safeAssessments.map((a) => ({
      name: `#${a.id}`,
      date: formatShortDate(a.timestamp),
      EAL: a.eal,
      "VaR-95": a.var_95,
      "CVaR-95": a.cvar_95,
    }));
  }, [safeAssessments]);

  const columns: Column<AssessmentRecordItem>[] = [
    {
      key: "id",
      header: "Assessment Run",
      sortable: true,
      render: (row) => (
        <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
          Run #{row.id}
        </span>
      ),
    },
    {
      key: "timestamp",
      header: "Timestamp",
      sortable: true,
      render: (row) => (
        <span className="text-xs text-slate-700 dark:text-slate-300">
          {formatDate(row.timestamp)}
        </span>
      ),
    },
    {
      key: "lef",
      header: "Loss Event Freq (LEF)",
      sortable: true,
      align: "center",
      render: (row) => (
        <span className="font-mono text-xs text-slate-600 dark:text-slate-400">
          {(row.lef * 100).toFixed(1)}% / yr
        </span>
      ),
    },
    {
      key: "lm_mean",
      header: "Loss Magnitude Mean",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono text-xs text-slate-700 dark:text-slate-300">
          {formatINR(row.lm_mean)}
        </span>
      ),
    },
    {
      key: "eal",
      header: "Expected Annual Loss",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono font-bold text-slate-900 dark:text-slate-100">
          {formatINR(row.eal)}
        </span>
      ),
    },
    {
      key: "var_95",
      header: "VaR-95%",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono text-xs text-amber-600 dark:text-amber-400 font-semibold">
          {formatINR(row.var_95)}
        </span>
      ),
    },
    {
      key: "cvar_95",
      header: "CVaR-95%",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono text-xs text-rose-600 dark:text-rose-400 font-semibold">
          {formatINR(row.cvar_95)}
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
            Assessment & Refresh History
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Audit trail of quantitative risk evaluations, parameter snapshots, and loss drift over time (FR-17).
          </p>
        </div>
        <button
          onClick={fetchHistory}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 shadow-2xs transition-colors"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {loading ? (
        <StateView state="loading" message="Loading historical risk assessments..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchHistory} />
      ) : (
        <>
          {/* Metrics Row */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              title="Assessments Persisted"
              value={String(safeAssessments.length)}
              subtitle="Total logged simulations"
              dataLabel="simulated"
            />
            <MetricCard
              title="Latest Baseline EAL"
              value={formatINR(latestAssessment?.eal || 0)}
              subtitle={latestAssessment ? `Run #${latestAssessment.id}` : "No runs"}
              dataLabel="simulated"
            />
            <MetricCard
              title="Peak Historical EAL"
              value={formatINR(maxEal)}
              subtitle="Worst recorded point"
              dataLabel="simulated"
            />
          </div>

          {/* Historical Trend Chart */}
          {chartData.length > 0 && (
            <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-indigo-500" />
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                    Risk Progression Over Time (EAL, VaR, CVaR)
                  </h3>
                </div>
                <span className="text-xs text-slate-400 font-mono">Unit: INR (₹)</span>
              </div>

              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 10, right: 20, left: 20, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tickFormatter={(val) => `₹${(val / 100000).toFixed(0)}L`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val: any) => [formatINR(Number(val)), ""]} />
                    <Legend />
                    <Line type="monotone" dataKey="EAL" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} />
                    <Line type="monotone" dataKey="VaR-95" stroke="#f59e0b" strokeWidth={2} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="CVaR-95" stroke="#ef4444" strokeWidth={2} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* History Data Table */}
          {safeAssessments.length === 0 ? (
            <StateView
              state="empty"
              title="No assessments recorded"
              message="Run an assessment via the Risk Analysis tab to establish historical baselines."
            />
          ) : (
            <DataTable
              data={[...safeAssessments].reverse()}
              columns={columns}
              keyExtractor={(row) => row.id}
              pageSize={10}
              caption="Assessment historical records audit trail"
            />
          )}
        </>
      )}
    </div>
  );
}
