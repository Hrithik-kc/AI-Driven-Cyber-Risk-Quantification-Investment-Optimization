import React from "react";
import { AlertTriangle, Clock, Loader2 } from "lucide-react";

export type ViewState =
  | "loading"
  | "empty"
  | "success"
  | "warning"
  | "stale"
  | "error";

interface StateViewProps {
  state: ViewState;
  title?: string;
  message?: string;
  onRetry?: () => void;
  children?: React.ReactNode;
  action?: React.ReactNode;
}

export function StateView({
  state,
  title,
  message,
  onRetry,
  children,
  action,
}: StateViewProps) {
  if (state === "loading") {
    return (
      <div
        className="flex flex-col items-center justify-center p-12 text-center bg-surface-container-low border border-outline rounded-sm"
        role="status"
        aria-live="polite"
      >
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-3" aria-hidden="true" />
        <h3 className="font-headline text-headline-md text-on-surface">
          {title || "Loading quantitative telemetry..."}
        </h3>
        <p className="font-body text-body-sm text-on-surface-variant mt-1">
          {message || "Querying backend simulation engine"}
        </p>
      </div>
    );
  }

  if (state === "empty") {
    return (
      <section
        className="bg-surface-container-low border border-outline rounded-sm p-gutter-xl flex flex-col justify-between gap-gutter-lg"
        role="region"
        aria-label={title || "No data available"}
      >
        <div className="flex flex-col gap-gutter-sm">
          <span className="font-label text-label-sm text-secondary">[ EMPTY STATE · NO DATA LOADED ]</span>
          <h2 className="font-headline text-headline-md text-on-surface">
            {title || "No Asset or Vulnerability Datasets Loaded"}
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant max-w-2xl leading-relaxed">
            {message || "The platform requires ingested security telemetry or uploaded CSV inventories to quantify financial exposure (EAL, VaR, CVaR)."}
          </p>
        </div>
        {action && <div className="flex flex-wrap gap-gutter-sm pt-gutter-sm">{action}</div>}
      </section>
    );
  }

  if (state === "error") {
    return (
      <section
        className="bg-error-container/20 border border-error rounded-sm p-gutter-xl flex flex-col justify-between gap-gutter-lg"
        role="alert"
      >
        <div className="flex flex-col gap-gutter-sm">
          <span className="font-label text-label-sm text-error">[ STATE · ENGINE UNREACHABLE ]</span>
          <h2 className="font-headline text-headline-md text-on-surface">
            {title || "Service Temporarily Unavailable"}
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant max-w-2xl leading-relaxed">
            {message || "Unable to reach the quantification service at /api/health. Telemetry and calculations remain cached or offline."}
          </p>
        </div>
        <div className="flex flex-wrap gap-gutter-sm pt-gutter-sm">
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="px-gutter-md py-gutter-sm rounded-sm bg-error text-on-error font-label text-label-md hover:opacity-90 transition-opacity"
            >
              $ retry connection
            </button>
          )}
          {action}
        </div>
      </section>
    );
  }

  if (state === "warning" || state === "stale") {
    const Icon = state === "warning" ? AlertTriangle : Clock;
    return (
      <div
        role="alert"
        className="bg-warning-container/30 border border-warning rounded-sm p-gutter-lg flex items-start gap-gutter-md"
      >
        <Icon className="h-5 w-5 text-warning shrink-0 mt-0.5" aria-hidden="true" />
        <div className="space-y-1">
          <h3 className="font-title text-title-md text-on-warning-container font-semibold">
            {title || "Assessment Telemetry Stale"}
          </h3>
          <p className="font-body text-body-sm text-on-surface-variant leading-relaxed">
            {message || "Telemetry exceeds recommended freshness boundaries. Risk figures may not reflect recent network changes."}
          </p>
          {action && <div className="pt-2">{action}</div>}
        </div>
      </div>
    );
  }

  return <div>{children}</div>;
}
