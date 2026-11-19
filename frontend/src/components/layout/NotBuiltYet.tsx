import React from "react";
import Link from "next/link";
import { Hammer, ArrowLeft, Database } from "lucide-react";

interface NotBuiltYetProps {
  moduleName: string;
  description?: string;
}

export function NotBuiltYet({ moduleName, description }: NotBuiltYetProps) {
  return (
    <div className="flex flex-col items-center justify-center p-12 my-8 border border-dashed border-slate-300 dark:border-slate-800 rounded-xl bg-white/60 dark:bg-slate-900/40 text-center max-w-2xl mx-auto shadow-2xs">
      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 mb-4">
        <Hammer className="h-7 w-7" aria-hidden="true" />
      </div>

      <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
        {moduleName} (Not built yet)
      </h1>

      <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 max-w-md">
        {description ||
          "This module is part of a subsequent frontend delivery slice. In this slice, the App Shell, Data Sources ingestion, and Overview Dashboard are active."}
      </p>

      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        <Link
          href="/overview"
          className="inline-flex items-center gap-2 rounded-md bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-2xs hover:bg-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:ring-offset-2 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Return to Overview</span>
        </Link>
        <Link
          href="/data-sources"
          className="inline-flex items-center gap-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-50 transition-colors"
        >
          <Database className="h-4 w-4 text-slate-500" />
          <span>Go to Data Sources</span>
        </Link>
      </div>
    </div>
  );
}

