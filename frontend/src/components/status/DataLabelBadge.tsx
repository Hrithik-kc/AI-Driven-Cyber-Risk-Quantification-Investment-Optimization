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
  showIcon = true,
}: DataLabelBadgeProps) {
  const normalized = (label || "synthetic").toLowerCase() as DataLabel;

  const styleConfig: Record<
    DataLabel,
    { bg: string; text: string; border: string; dot: string; title: string }
  > = {
    observed: {
      bg: "bg-emerald-50 dark:bg-emerald-950/40",
      text: "text-emerald-800 dark:text-emerald-300",
      border: "border-emerald-200 dark:border-emerald-800",
      dot: "bg-emerald-500",
      title: "Observed direct security telemetry from live enterprise systems",
    },
    user_provided: {
      bg: "bg-sky-50 dark:bg-sky-950/40",
      text: "text-sky-800 dark:text-sky-300",
      border: "border-sky-200 dark:border-sky-800",
      dot: "bg-sky-500",
      title: "User-provided assumptions or manual inputs",
    },
    synthetic: {
      bg: "bg-amber-50 dark:bg-amber-950/40",
      text: "text-amber-800 dark:text-amber-300",
      border: "border-amber-200 dark:border-amber-800",
      dot: "bg-amber-500",
      title: "Synthetically generated benchmark data for simulation",
    },
    predicted: {
      bg: "bg-purple-50 dark:bg-purple-950/40",
      text: "text-purple-800 dark:text-purple-300",
      border: "border-purple-200 dark:border-purple-800",
      dot: "bg-purple-500",
      title: "Machine learning model risk predictions",
    },
    imported: {
      bg: "bg-teal-50 dark:bg-teal-950/40",
      text: "text-teal-800 dark:text-teal-300",
      border: "border-teal-200 dark:border-teal-800",
      dot: "bg-teal-500",
      title: "Imported batch dataset records",
    },
    simulated: {
      bg: "bg-slate-100 dark:bg-slate-800",
      text: "text-slate-800 dark:text-slate-200",
      border: "border-slate-300 dark:border-slate-700",
      dot: "bg-slate-500",
      title: "Monte Carlo simulated distributions",
    },
  };

  const current = styleConfig[normalized] || styleConfig.synthetic;
  const sizeClasses =
    size === "sm"
      ? "px-2 py-0.5 text-xs gap-1"
      : "px-2.5 py-1 text-xs font-medium gap-1.5";

  return (
    <span
      className={`inline-flex items-center rounded-full border ${current.bg} ${current.text} ${current.border} ${sizeClasses}`}
      title={current.title}
      role="status"
      aria-label={`Data origin: ${normalized}`}
    >
      {showIcon && (
        <span
          className={`h-1.5 w-1.5 rounded-full ${current.dot}`}
          aria-hidden="true"
        />
      )}
      <span className="capitalize">{normalized.replace("_", " ")}</span>
    </span>
  );
}

