import React from "react";
import { DataLabelBadge } from "../status/DataLabelBadge";
import { DataLabel } from "@/lib/types/api";

interface SimulationMeta {
  confidenceLevel?: number | string;
  horizon?: string;
  simulationMethod?: string;
  seed?: number | string;
  currency?: string;
}

interface MetricCardProps {
  title: string;
  value: string;
  subtitle?: string;
  deltaText?: string;
  deltaType?: "positive" | "negative" | "neutral";
  dataLabel?: DataLabel;
  simulationMeta?: SimulationMeta;
  helpText?: string;
}

export function MetricCard({
  title,
  value,
  subtitle,
  deltaText,
  deltaType = "neutral",
  dataLabel = "simulated",
  simulationMeta,
  helpText,
}: MetricCardProps) {
  const deltaColors = {
    positive: "text-emerald-700 bg-emerald-50 border-emerald-200 dark:text-emerald-300 dark:bg-emerald-950/40",
    negative: "text-rose-700 bg-rose-50 border-rose-200 dark:text-rose-300 dark:bg-rose-950/40",
    neutral: "text-slate-600 bg-slate-50 border-slate-200 dark:text-slate-300 dark:bg-slate-800",
  };

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-5 shadow-xs flex flex-col justify-between">
      <div>
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {title}
          </h3>
          <DataLabelBadge label={dataLabel} size="sm" />
        </div>

        <div className="mt-3 flex items-baseline gap-2">
          <span className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            {value}
          </span>
          {subtitle && (
            <span className="text-xs text-slate-500 dark:text-slate-400">
              {subtitle}
            </span>
          )}
        </div>

        {deltaText && (
          <div className="mt-2 flex items-center gap-1.5">
            <span
              className={`inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium border ${deltaColors[deltaType]}`}
            >
              {deltaText}
            </span>
          </div>
        )}

        {helpText && (
          <p className="mt-2 text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
            {helpText}
          </p>
        )}
      </div>

      {simulationMeta && (
        <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-500 dark:text-slate-400 font-mono">
          {simulationMeta.confidenceLevel && (
            <span>
              Conf:{" "}
              {typeof simulationMeta.confidenceLevel === "number"
                ? `${simulationMeta.confidenceLevel}%`
                : simulationMeta.confidenceLevel}
            </span>
          )}
          {simulationMeta.horizon && <span>Horizon: {simulationMeta.horizon}</span>}
          {simulationMeta.seed !== undefined && <span>Seed: {simulationMeta.seed}</span>}
          {simulationMeta.currency && <span>Curr: {simulationMeta.currency}</span>}
          {simulationMeta.simulationMethod && (
            <span className="truncate max-w-[140px]" title={simulationMeta.simulationMethod}>
              Method: {simulationMeta.simulationMethod}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

