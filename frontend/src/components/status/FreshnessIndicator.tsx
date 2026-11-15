import React from "react";
import { formatDate } from "@/lib/format";

interface FreshnessIndicatorProps {
  timestamp: string | null | undefined;
  thresholdHours?: number;
  label?: string;
  sourceStatus?: string;
}

export function FreshnessIndicator({
  timestamp,
  thresholdHours = 24,
  label = "Last sync",
  sourceStatus,
}: FreshnessIndicatorProps) {
  if (!timestamp) {
    return (
      <span className="inline-flex items-center text-xs text-slate-500 gap-1.5">
        <span className="h-2 w-2 rounded-full bg-slate-400" aria-hidden="true" />
        <span>No sync recorded</span>
      </span>
    );
  }

  const syncDate = new Date(timestamp);
  const now = new Date();
  const diffHours = (now.getTime() - syncDate.getTime()) / (1000 * 60 * 60);
  const isStale = diffHours > thresholdHours;

  let dotColor = "bg-emerald-500";
  let statusText = "Fresh";

  if (sourceStatus === "error" || sourceStatus === "unavailable") {
    dotColor = "bg-rose-500";
    statusText = "Error";
  } else if (isStale) {
    dotColor = "bg-amber-500";
    statusText = `Stale (> ${thresholdHours}h)`;
  } else if (sourceStatus === "simulated") {
    dotColor = "bg-blue-500";
    statusText = "Simulated";
  }

  return (
    <div
      className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300"
      title={`${label}: ${formatDate(timestamp)} (${statusText})`}
    >
      <span className={`h-2 w-2 rounded-full ${dotColor}`} aria-hidden="true" />
      <span>
        {label}: <time dateTime={timestamp}>{formatDate(timestamp)}</time>
      </span>
      {isStale && (
        <span className="rounded bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200 px-1.5 py-0.2 font-medium">
          Stale
        </span>
      )}
    </div>
  );
}

