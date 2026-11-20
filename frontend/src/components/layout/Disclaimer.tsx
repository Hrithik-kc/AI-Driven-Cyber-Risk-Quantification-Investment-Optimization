import React from "react";
import { Info } from "lucide-react";

export function Disclaimer() {
  return (
    <aside
      aria-label="Statutory risk estimation disclaimer"
      className="bg-warning-container border-b border-warning px-gutter-lg py-gutter-xs flex items-center justify-center gap-gutter-sm text-center shrink-0"
    >
      <Info className="w-3.5 h-3.5 text-warning shrink-0" aria-hidden="true" />
      <p className="font-label text-label-sm text-on-warning-container">
        All risk, financial, optimization and framework-coverage outputs are estimates requiring qualified review.
      </p>
    </aside>
  );
}
