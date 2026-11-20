"use client";

import React from "react";
import { DataLabel } from "@/lib/types/api";

interface FooterProps {
  apiOnline?: boolean;
  latestDatasetVersion?: string | number | null;
  latestDatasetLabel?: DataLabel | string | null;
  assessmentId?: number | null;
  assessmentAge?: string | null;
  appVersion?: string;
  onOpenShortcuts?: () => void;
}

export function Footer({
  apiOnline = true,
  latestDatasetVersion,
  latestDatasetLabel,
  assessmentId,
  assessmentAge,
  appVersion = "v0.1.0",
  onOpenShortcuts,
}: FooterProps) {
  return (
    <footer className="bg-surface-dim border-t border-outline px-gutter-lg py-gutter-xs flex flex-wrap items-center justify-between gap-gutter-md font-label text-label-sm text-on-surface-variant shrink-0 select-none z-20">
      {/* Left Status Identifiers */}
      <div className="flex flex-wrap items-center gap-gutter-md tabular-nums">
        <span className={apiOnline ? "text-primary font-semibold" : "text-error font-semibold"}>
          [0] API: {apiOnline ? "ONLINE" : "OFFLINE"}
        </span>

        <span>
          dataset:
          {latestDatasetVersion != null ? `v${latestDatasetVersion}` : "none"}{" "}
          {latestDatasetLabel ? `[${String(latestDatasetLabel).toUpperCase()}]` : "[UNLABELED]"}
        </span>

        <span>
          {assessmentId != null ? (
            `RUN-${String(assessmentId).padStart(2, "0")} (${assessmentAge || "recent"})`
          ) : (
            "RUN: None"
          )}
        </span>
      </div>

      {/* Center Disclaimer Notice */}
      <div className="text-on-surface-variant text-center">
        Estimates only — qualified review required
      </div>

      {/* Right App Metadata & Shortcut Launcher */}
      <div className="flex items-center gap-gutter-md">
        <span>{appVersion}</span>
        <button
          type="button"
          onClick={onOpenShortcuts}
          className="text-secondary hover:text-on-surface hover:underline transition-colors focus:outline-none focus:ring-1 focus:ring-secondary rounded-xs"
        >
          ? shortcuts
        </button>
      </div>
    </footer>
  );
}
