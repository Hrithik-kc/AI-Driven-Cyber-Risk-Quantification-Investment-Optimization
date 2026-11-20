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
      <span className="inline-flex items-center gap-gutter-xs font-label text-label-sm text-on-surface-variant">
        <span className="h-1.5 w-1.5 rounded-full bg-on-surface-variant" aria-hidden="true" />
        <span>No sync recorded</span>
      </span>
    );
  }

  const syncDate = new Date(timestamp);
  const now = new Date();
  const diffHours = (now.getTime() - syncDate.getTime()) / (1000 * 60 * 60);
  const isStale = diffHours > thresholdHours;

  let dotColor = "bg-primary";
  let statusBadge = (
    <span className="px-gutter-xs py-0.5 rounded-xs bg-primary-container text-on-primary-container border border-primary text-[10px] font-semibold">
      FRESH
    </span>
  );

  if (sourceStatus === "error" || sourceStatus === "unavailable") {
    dotColor = "bg-error";
    statusBadge = (
      <span className="px-gutter-xs py-0.5 rounded-xs bg-error-container text-on-error-container border border-error text-[10px] font-semibold">
        ERROR
      </span>
    );
  } else if (isStale) {
    dotColor = "bg-warning";
    statusBadge = (
      <span className="px-gutter-xs py-0.5 rounded-xs bg-warning-container text-on-warning-container border border-warning text-[10px] font-semibold">
        STALE (&gt;{thresholdHours}h)
      </span>
    );
  } else if (sourceStatus === "simulated") {
    dotColor = "bg-secondary";
    statusBadge = (
      <span className="px-gutter-xs py-0.5 rounded-xs bg-secondary-container text-on-secondary-container border border-secondary text-[10px] font-semibold">
        SIMULATED
      </span>
    );
  }

  return (
    <div
      className="inline-flex items-center gap-gutter-sm font-label text-label-sm text-on-surface"
      title={`${label}: ${formatDate(timestamp)}`}
    >
      <span className={`h-2 w-2 rounded-full ${dotColor}`} aria-hidden="true" />
      <span className="text-on-surface-variant">
        {label}: <time dateTime={timestamp} className="text-on-surface">{formatDate(timestamp)}</time>
      </span>
      {statusBadge}
    </div>
  );
}
