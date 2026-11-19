"use client";

import React from "react";
import { Menu, Building2, UploadCloud } from "lucide-react";
import Link from "next/link";

interface HeaderProps {
  onMenuToggle: () => void;
}

export function Header({ onMenuToggle }: HeaderProps) {
  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-200 bg-white/95 px-4 sm:px-6 backdrop-blur-xs dark:border-slate-800 dark:bg-slate-900/95">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuToggle}
          className="p-2 text-slate-600 hover:text-slate-900 rounded-md lg:hidden dark:text-slate-400 dark:hover:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          aria-label="Open sidebar"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
          <Building2 className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <span className="font-semibold text-slate-900 dark:text-slate-100">
            Default Organization
          </span>
          <span className="hidden sm:inline-block text-slate-300 dark:text-slate-700">|</span>
          <span className="hidden sm:inline-block text-slate-500 font-mono text-[11px]">
            Tenant: default
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Link
          href="/data-sources"
          className="inline-flex items-center gap-1.5 rounded-md bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100 border border-indigo-200 transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <UploadCloud className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
          <span>Upload CSV</span>
        </Link>
      </div>
    </header>
  );
}

