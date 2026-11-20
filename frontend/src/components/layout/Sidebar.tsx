"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Server,
  Bug,
  ChartLine,
  FlaskConical,
  Wallet,
  Database,
  ShieldCheck,
  History,
  FileText,
  BookOpen,
  X,
} from "lucide-react";

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  hint: string;
}

const NAVIGATION_ITEMS: NavItem[] = [
  { name: "Overview", href: "/overview", icon: LayoutDashboard, hint: "g o" },
  { name: "Assets", href: "/assets", icon: Server, hint: "g a" },
  { name: "Vulnerabilities", href: "/vulnerabilities", icon: Bug, hint: "g v" },
  { name: "Risk Analysis", href: "/risk-analysis", icon: ChartLine, hint: "g r" },
  { name: "Scenarios & Stress", href: "/scenarios", icon: FlaskConical, hint: "g s" },
  { name: "Investments", href: "/investments", icon: Wallet, hint: "g i" },
  { name: "Data Sources", href: "/data-sources", icon: Database, hint: "g d" },
  { name: "Governance", href: "/governance", icon: ShieldCheck, hint: "g m" },
  { name: "History", href: "/history", icon: History, hint: "g h" },
  { name: "Reports", href: "/reports", icon: FileText, hint: "g p" },
  { name: "Methodology", href: "/methodology", icon: BookOpen, hint: "g ?" },
];

interface SessionMeta {
  seed?: number | string | null;
  iterations?: number | null;
  currency?: string | null;
}

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  sessionMeta?: SessionMeta;
  userRole?: string;
}

export function Sidebar({ isOpen, onClose, sessionMeta, userRole }: SidebarProps) {
  const pathname = usePathname();

  const isAdmin = userRole === "super_admin" || userRole === "admin";
  const isSuper = userRole === "super_admin";

  return (
    <>
      {/* Mobile Backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-surface/80 lg:hidden backdrop-blur-xs"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      {/* Sidebar Container */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col justify-between w-60 bg-surface-container-low border-r border-outline py-gutter-lg transition-transform duration-surface-enter lg:static lg:translate-x-0 lg:w-60 lg:shrink-0 ${
          isOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        }`}
      >
        {/* Mobile Close Bar */}
        <div className="flex items-center justify-between px-gutter-md pb-gutter-sm border-b border-outline-variant lg:hidden">
          <span className="font-label text-label-md text-on-surface font-semibold">
            [ NAVIGATION ]
          </span>
          <button
            type="button"
            onClick={onClose}
            className="p-1 text-on-surface-variant hover:text-on-surface rounded-xs focus:outline-none focus:ring-1 focus:ring-primary"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation List */}
        <nav
          aria-label="Primary navigation"
          className="flex flex-col gap-gutter-xs px-gutter-sm mt-gutter-xs overflow-y-auto"
        >
          {NAVIGATION_ITEMS.map((item) => {
            const isActive =
              pathname === item.href ||
              (item.href !== "/overview" && pathname.startsWith(item.href));
            const Icon = item.icon;

            return (
              <Link
                key={item.name}
                href={item.href}
                onClick={onClose}
                aria-current={isActive ? "page" : undefined}
                className={`flex items-center justify-between px-gutter-sm py-gutter-sm rounded-xs font-label text-label-md transition-colors duration-state-change ${
                  isActive
                    ? "bg-primary-container border border-primary text-on-primary-container font-semibold"
                    : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface border border-transparent"
                }`}
              >
                <span className="flex items-center gap-gutter-sm">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.name}</span>
                </span>
                <span
                  className={`text-label-sm ${
                    isActive ? "opacity-90 font-mono" : "opacity-40 font-mono"
                  }`}
                >
                  {item.hint}
                </span>
              </Link>
            );
          })}

          {isAdmin && (
            <div className="pt-2 mt-2 border-t border-outline-variant">
              <span className="px-gutter-sm font-label text-[10px] text-on-surface-variant uppercase tracking-wider">
                Administration
              </span>
              <div className="flex flex-col gap-1 mt-1">
                {isSuper && (
                  <Link
                    href="/admin/super"
                    onClick={onClose}
                    className="flex items-center gap-gutter-sm px-gutter-sm py-1.5 rounded-xs font-label text-label-sm text-primary hover:bg-surface-container"
                  >
                    <span>⚡ Super Admin Portal</span>
                  </Link>
                )}
                <Link
                  href="/admin/org"
                  onClick={onClose}
                  className="flex items-center gap-gutter-sm px-gutter-sm py-1.5 rounded-xs font-label text-label-sm text-secondary hover:bg-surface-container"
                >
                  <span>🏢 Org Admin Portal</span>
                </Link>
              </div>
            </div>
          )}
        </nav>

        {/* Bottom [ SESSION ] Box (strictly from API) */}
        <div className="px-gutter-md pt-gutter-lg border-t border-outline-variant">
          <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-sm font-label text-label-sm text-on-surface-variant">
            <div className="text-primary font-semibold mb-gutter-xs tracking-wider">
              [ SESSION ]
            </div>
            <div className="tabular-nums">
              Seed: {sessionMeta?.seed != null ? sessionMeta.seed : "not reported by the API"}
            </div>
            <div className="tabular-nums">
              N: {sessionMeta?.iterations != null ? sessionMeta.iterations.toLocaleString() : "not reported by the API"}
            </div>
            <div>
              Currency: {sessionMeta?.currency != null ? sessionMeta.currency : "not reported by the API"}
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
