import React from "react";
import { Info } from "lucide-react";

export function Disclaimer() {
  return (
    <aside
      aria-label="Statutory risk estimation disclaimer"
      className="bg-slate-900 border-t border-slate-800 text-slate-300 py-2.5 px-4 text-xs font-normal text-center flex items-center justify-center gap-2"
    >
      <Info className="h-4 w-4 text-amber-400 shrink-0" aria-hidden="true" />
      <span>
        <strong>Notice:</strong> All risk, financial, optimization and framework-coverage outputs are quantitative estimates requiring qualified review. They do not constitute an insurance warranty or absolute loss guarantee.
      </span>
    </aside>
  );
}

