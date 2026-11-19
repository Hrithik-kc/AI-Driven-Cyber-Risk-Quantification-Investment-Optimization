import React from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Clock, Inbox, Loader2 } from "lucide-react";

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
        className="flex flex-col items-center justify-center p-12 text-center"
        role="status"
        aria-live="polite"
      >
        <Loader2 className="h-8 w-8 animate-spin text-indigo-600 mb-3" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
          {title || "Loading quantitative data..."}
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          {message || "Querying backend simulation engine"}
        </p>
      </div>
    );
  }

  if (state === "empty") {
    return (
      <div
        className="flex flex-col items-center justify-center p-12 border border-dashed border-slate-300 dark:border-slate-700 rounded-lg text-center bg-white/50 dark:bg-slate-900/50"
        role="region"
        aria-label={title || "No data available"}
      >
        <Inbox className="h-10 w-10 text-slate-400 mb-3" aria-hidden="true" />
        <h3 className="text-base font-semibold text-slate-800 dark:text-slate-200">
          {title || "No Data Available"}
        </h3>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-md">
          {message || "No records or assessments found in the current scope."}
        </p>
        {action && <div className="mt-4">{action}</div>}
      </div>
    );
  }

  if (state === "error") {
    return (
      <div
        className="flex flex-col items-center justify-center p-8 border border-rose-200 bg-rose-50/50 dark:border-rose-900 dark:bg-rose-950/20 rounded-lg text-center"
        role="alert"
      >
        <AlertCircle className="h-8 w-8 text-rose-600 mb-2" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-rose-900 dark:text-rose-200">
          {title || "Operation or Connection Failed"}
        </h3>
        <p className="text-xs text-rose-700 dark:text-rose-300 mt-1 max-w-lg">
          {message || "Unable to communicate with the cyber risk optimization service."}
        </p>
        <div className="mt-4 flex gap-3">
          {onRetry && (
            <button
              onClick={onRetry}
              className="rounded-md bg-rose-600 hover:bg-rose-700 text-white text-xs font-medium px-3.5 py-1.5 focus:outline-none focus:ring-2 focus:ring-rose-500 focus:ring-offset-2 transition-colors"
            >
              Retry Request
            </button>
          )}
          {action}
        </div>
      </div>
    );
  }

  if (state === "warning" || state === "stale") {
    const Icon = state === "warning" ? AlertTriangle : Clock;
    return (
      <div className="rounded-lg border border-amber-200 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/20 p-4">
        <div className="flex items-start gap-3">
          <Icon className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="flex-1">
            <h4 className="text-sm font-semibold text-amber-900 dark:text-amber-200">
              {title || (state === "stale" ? "Data Stale" : "Notice")}
            </h4>
            <p className="text-xs text-amber-800 dark:text-amber-300 mt-0.5">
              {message}
            </p>
            {children && <div className="mt-3">{children}</div>}
          </div>
          {onRetry && (
            <button
              onClick={onRetry}
              className="text-xs text-amber-800 underline font-medium hover:text-amber-950"
            >
              Refresh
            </button>
          )}
        </div>
      </div>
    );
  }

  // Success state with optional banner
  return (
    <div>
      {title && (
        <div className="flex items-center gap-2 p-3 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-md text-xs mb-4">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" aria-hidden="true" />
          <span>{title}</span>
        </div>
      )}
      {children}
    </div>
  );
}

