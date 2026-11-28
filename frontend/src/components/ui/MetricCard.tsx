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
  valueColor?: "primary" | "warning" | "error" | "secondary" | "tertiary" | "default";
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
  valueColor = "primary",
}: MetricCardProps) {
  const valueColorClasses = {
    primary: "text-primary",
    warning: "text-warning",
    error: "text-error",
    secondary: "text-secondary",
    tertiary: "text-tertiary",
    default: "text-on-surface",
  };

  const deltaColors = {
    positive: "bg-primary-container text-on-primary-container border-primary",
    negative: "bg-error-container text-on-error-container border-error",
    neutral: "bg-surface-dim text-on-surface-variant border-outline-variant",
  };

  return (
    <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col justify-between min-w-0 overflow-hidden">
      <div className="min-w-0">
        <div className="flex items-start justify-between gap-gutter-sm">
          <h3 className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant truncate">
            {title}
          </h3>
          {dataLabel && <DataLabelBadge label={dataLabel} size="sm" />}
        </div>

        <div className="mt-gutter-xs flex flex-col gap-0.5 min-w-0">
          <span
            className={`font-display text-2xl xl:text-3xl tabular-nums tracking-tight truncate ${valueColorClasses[valueColor]}`}
          >
            {value}
          </span>
          {subtitle && (
            <span className="font-label text-label-sm text-on-surface-variant truncate">
              {subtitle}
            </span>
          )}
        </div>

        {deltaText && (
          <div className="mt-gutter-xs flex items-center gap-gutter-xs">
            <span
              className={`inline-flex items-center px-gutter-xs py-0.5 rounded-xs font-label text-label-sm border ${deltaColors[deltaType]}`}
            >
              {deltaText}
            </span>
          </div>
        )}

        {helpText && (
          <p className="mt-gutter-xs font-body text-body-sm text-on-surface-variant leading-relaxed">
            {helpText}
          </p>
        )}
      </div>

      {simulationMeta && (
        <div className="mt-gutter-md pt-gutter-sm border-t border-outline-variant flex flex-wrap gap-x-gutter-md gap-y-gutter-xs font-label text-label-sm text-on-surface-variant tabular-nums">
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
            <span className="truncate max-w-[160px]" title={simulationMeta.simulationMethod}>
              Method: {simulationMeta.simulationMethod}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
