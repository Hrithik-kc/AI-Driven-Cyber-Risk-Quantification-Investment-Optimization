import React from "react";
import { DataLabel } from "@/lib/types/api";

interface DataLabelBadgeProps {
  label: DataLabel | string | null | undefined;
  size?: "sm" | "md";
  showIcon?: boolean;
}

export function DataLabelBadge({
  label,
  size = "md",
  showIcon = false,
}: DataLabelBadgeProps) {
  const normalized = (label || "synthetic").toLowerCase() as DataLabel;

  const styleConfig: Record<
    DataLabel,
    { badgeClass: string; dotClass: string; title: string; displayLabel: string }
  > = {
    observed: {
      badgeClass:
        "bg-secondary-container text-on-secondary-container border border-secondary",
      dotClass: "bg-secondary",
      title: "Direct telemetry or verified scanner discovery from internal systems",
      displayLabel: "OBSERVED",
    },
    user_provided: {
      badgeClass:
        "bg-primary-container text-on-primary-container border border-primary",
      dotClass: "bg-primary",
      title: "Analyst-configured input or organizational financial assumption",
      displayLabel: "USER_PROVIDED",
    },
    predicted: {
      badgeClass:
        "bg-tertiary-container text-on-tertiary-container border border-tertiary",
      dotClass: "bg-tertiary",
      title: "Machine learning statistical estimate for triage prioritization",
      displayLabel: "PREDICTED",
    },
    synthetic: {
      badgeClass:
        "bg-warning-container text-on-warning-container border border-warning",
      dotClass: "bg-warning",
      title: "Synthetically calibrated benchmark or sandbox demo data",
      displayLabel: "SYNTHETIC",
    },
    imported: {
      badgeClass:
        "bg-surface-container-high text-on-surface border border-outline",
      dotClass: "bg-on-surface-variant",
      title: "Batch dataset imported via CSV / JSON",
      displayLabel: "IMPORTED",
    },
    simulated: {
      badgeClass:
        "bg-surface-dim text-on-surface-variant border border-outline",
      dotClass: "bg-on-surface-variant",
      title: "Monte Carlo stochastic loss simulation output",
      displayLabel: "SIMULATED",
    },
  };

  const current = styleConfig[normalized] || styleConfig.synthetic;
  const paddingClass =
    size === "sm" ? "px-gutter-xs py-0.5 text-[10px]" : "px-gutter-xs py-0.5 text-label-sm";

  return (
    <span
      className={`inline-flex items-center gap-gutter-xs rounded-xs font-label uppercase tracking-wider font-semibold ${current.badgeClass} ${paddingClass}`}
      title={current.title}
      role="status"
      aria-label={`Data provenance: ${current.displayLabel}`}
    >
      {showIcon && (
        <span
          className={`h-1.5 w-1.5 rounded-full ${current.dotClass}`}
          aria-hidden="true"
        />
      )}
      <span>{current.displayLabel}</span>
    </span>
  );
}
