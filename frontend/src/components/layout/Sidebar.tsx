"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Server,
  ShieldAlert,
  TrendingUp,
  Activity,
  Calculator,
  Database,
  FileCheck2,
  History,
  FileSpreadsheet,
  BookOpen,
  Shield,
  X,
} from "lucide-react";

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  implemented: boolean;
}

const NAVIGATION_ITEMS: NavItem[] = [
  { name: "Overview", href: "/overview", icon: LayoutDashboard, implemented: true },
  { name: "Assets", href: "/assets", icon: Server, implemented: false },
  { name: "Vulnerabilities", href: "/vulnerabilities", icon: ShieldAlert, implemented: false },
  { name: "Risk Analysis", href: "/risk-analysis", icon: TrendingUp, implemented: false },
  { name: "Scenarios and Stress Tests", href: "/scenarios", icon: Activity, implemented: false },
  { name: "Investments and Remediation", href: "/investments", icon: Calculator, implemented: false },
  { name: "Data Sources", href: "/data-sources", icon: Database, implemented: true },
  { name: "Governance Mapping", href: "/governance", icon: FileCheck2, implemented: false },
  { name: "Assessment History", href: "/history", icon: History, implemented: false },
  { name: "Reports", href: "/reports", icon: FileSpreadsheet, implemented: false },
  { name: "Methodology", href: "/methodology", icon: BookOpen, implemented: false },
];

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const pathname = usePathname();

  return (
    <>
      {/* Mobile Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/60 lg:hidden backdrop-blur-xs"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Sidebar container */}
      <nav
        aria-label="Main Navigation"
        className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-slate-950 text-slate-200 transition-transform duration-300 ease-in-out lg:static lg:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand header */}
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-6">
          <Link href="/overview" className="flex items-center gap-2.5 font-bold tracking-tight text-white hover:text-indigo-400 transition-colors">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-md">
              <Shield className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-semibold leading-tight">CyberRisk</span>
              <span className="text-[10px] text-slate-400 font-mono tracking-wider uppercase">Quantification</span>
            </div>
          </Link>
          <button
            type="button"
            onClick={onClose}
            className="lg:hidden p-1.5 text-slate-400 hover:text-white rounded-md"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation list */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-1">
          {NAVIGATION_ITEMS.map((item) => {
            const isActive = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;

            return (
              <Link
                key={item.name}
                href={item.href}
                onClick={() => {
                  if (window.innerWidth < 1024) onClose();
                }}
                className={`group flex items-center justify-between rounded-md px-3 py-2 text-xs font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-600 text-white shadow-xs"
                    : "text-slate-300 hover:bg-slate-900 hover:text-white"
                }`}
                aria-current={isActive ? "page" : undefined}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 shrink-0 transition-colors ${
                      isActive ? "text-white" : "text-slate-400 group-hover:text-slate-200"
                    }`}
                  />
                  <span>{item.name}</span>
                </div>
                {!item.implemented && (
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                    Planned
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* System meta footer */}
        <div className="border-t border-slate-800 p-4 text-[11px] text-slate-400 flex flex-col gap-1">
          <div className="flex items-center justify-between">
            <span>Environment</span>
            <span className="font-mono text-emerald-400">Decision-Support</span>
          </div>
          <div className="flex items-center justify-between">
            <span>Currency</span>
            <span className="font-mono text-slate-300">INR (₹)</span>
          </div>
        </div>
      </nav>
    </>
  );
}

