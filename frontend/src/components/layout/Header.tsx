"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Search, Tag, Clock, EyeOff, User, LogOut } from "lucide-react";
import { useAuth } from "@/lib/auth-context";

interface HeaderProps {
  onMenuToggle?: () => void;
  onOpenCommand?: () => void;
  onOpenShortcuts?: () => void;
  assessmentId?: number | null;
  assessmentTimestamp?: string | null;
  apiOnline?: boolean;
}

export function Header({
  onMenuToggle,
  onOpenCommand,
  onOpenShortcuts,
  assessmentId,
  assessmentTimestamp,
  apiOnline = true,
}: HeaderProps) {
  const pathname = usePathname();
  const routeSegment = pathname === "/" ? "overview" : pathname.replace(/^\//, "");
  const { user, logout } = useAuth();

  const [legendOpen, setLegendOpen] = useState(false);
  const [reduceEffects, setReduceEffects] = useState(false);
  const legendRef = useRef<HTMLDivElement>(null);

  // Initialize reduce-effects from localStorage on client
  useEffect(() => {
    try {
      if (typeof window !== "undefined") {
        const stored = localStorage.getItem("cyberrisk_reduce_effects") === "true";
        if (stored) {
          document.body.classList.add("reduce-effects");
        }
      }
    } catch {
      // Ignored for storage restriction safety
    }
  }, []);

  const toggleReduceEffects = () => {
    setReduceEffects((prev) => {
      const next = !prev;
      if (next) {
        document.body.classList.add("reduce-effects");
      } else {
        document.body.classList.remove("reduce-effects");
      }
      try {
        localStorage.setItem("cyberrisk_reduce_effects", String(next));
      } catch {
        // Storage access safety
      }
      return next;
    });
  };

  // Close legend on outside click
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (legendRef.current && !legendRef.current.contains(e.target as Node)) {
        setLegendOpen(false);
      }
    }
    if (legendOpen) {
      document.addEventListener("mousedown", handleClickOutside);
      return () => document.removeEventListener("mousedown", handleClickOutside);
    }
  }, [legendOpen]);

  // Compute assessment age info
  const ageInfo = React.useMemo(() => {
    if (!assessmentTimestamp) return null;
    const assessed = new Date(assessmentTimestamp);
    const now = new Date();
    const diffMs = now.getTime() - assessed.getTime();
    if (isNaN(diffMs) || diffMs < 0) return null;
    const hours = Math.floor(diffMs / (1000 * 60 * 60));
    const days = Math.floor(hours / 24);

    let formatted = "";
    if (hours < 1) {
      const mins = Math.max(1, Math.floor(diffMs / (1000 * 60)));
      formatted = `${mins}m`;
    } else if (hours < 24) {
      formatted = `${hours}h`;
    } else {
      formatted = `${days}d`;
    }

    return {
      formatted,
      isStale: hours >= 24,
    };
  }, [assessmentTimestamp]);

  return (
    <>
      <header className="bg-surface-container-low border-b border-outline px-gutter-lg py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md sticky top-0 z-30">
        <div className="flex items-center gap-gutter-lg">
          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={onMenuToggle}
            className="p-1 text-on-surface-variant hover:text-on-surface rounded-xs lg:hidden focus:outline-none focus:ring-1 focus:ring-primary"
            aria-label="Toggle navigation sidebar"
          >
            <Menu className="h-5 w-5" />
          </button>

          {/* Terminal Logo Mark */}
          <div className="flex items-center gap-gutter-sm">
            <span
              className="w-7 h-7 rounded-xs bg-primary-container border border-primary flex items-center justify-center font-label text-label-md text-primary font-bold select-none"
              aria-hidden="true"
            >
              &gt;_
            </span>
            <span className="font-headline text-title-md text-on-surface tracking-tight">
              CyberRisk Terminal
            </span>
          </div>

          {/* Prompt-style Breadcrumb */}
          <div className="hidden md:flex items-center gap-gutter-xs px-gutter-md py-gutter-xs bg-surface-dim border border-outline-variant rounded-xs font-label text-label-md text-on-surface-variant">
            <span className="text-primary font-semibold">root@cyber-risk</span>
            <span>:</span>
            <span className="text-secondary font-semibold">~/{routeSegment}</span>
            <span>$</span>
            <span className="inline-block w-2 h-3.5 bg-primary terminal-cursor" aria-hidden="true" />
          </div>
        </div>

        {/* Right Action Chips */}
        <div className="flex flex-wrap items-center gap-gutter-sm">
          {/* Command Palette Trigger */}
          <button
            type="button"
            onClick={onOpenCommand}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors duration-state-change focus:outline-none focus:ring-1 focus:ring-primary"
          >
            <Search className="h-3.5 w-3.5 text-on-surface-variant" aria-hidden="true" />
            <span>Command</span>
            <kbd className="px-gutter-xs bg-surface-dim border border-outline-variant rounded-xs text-label-sm text-on-surface">
              Ctrl+K
            </kbd>
          </button>

          {/* Data Labels Legend Toggle */}
          <button
            type="button"
            onClick={() => setLegendOpen(!legendOpen)}
            aria-expanded={legendOpen}
            aria-haspopup="dialog"
            className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs bg-surface-container border border-outline text-on-surface-variant hover:text-secondary hover:border-secondary font-label text-label-sm transition-colors duration-state-change focus:outline-none focus:ring-1 focus:ring-secondary"
          >
            <Tag className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Data Labels</span>
          </button>

          {/* Assessment Age Chip */}
          {assessmentId != null && ageInfo ? (
            <span
              className={`inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs font-label text-label-sm tabular-nums border ${
                ageInfo.isStale
                  ? "bg-warning-container border-warning text-on-warning-container"
                  : "bg-surface-container border-outline text-on-surface-variant"
              }`}
              title={
                ageInfo.isStale
                  ? "Assessment is older than 24h. Recalculation recommended."
                  : "Assessment timestamp is within 24h freshness window."
              }
            >
              <Clock className="h-3 w-3" aria-hidden="true" />
              <span>
                RUN-{String(assessmentId).padStart(2, "0")} · {ageInfo.formatted}
                {ageInfo.isStale ? " [STALE]" : ""}
              </span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs bg-surface-dim border border-outline-variant font-label text-label-sm text-on-surface-variant">
              <span>No runs recorded</span>
            </span>
          )}

          {/* API Health Chip from real call */}
          {apiOnline ? (
            <span className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs bg-primary-container border border-primary text-on-primary-container font-label text-label-sm">
              <span className="w-2 h-2 rounded-full bg-primary" aria-hidden="true" />
              <span>API: ONLINE</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs bg-error-container border border-error text-on-error-container font-label text-label-sm">
              <span className="w-2 h-2 rounded-full bg-error" aria-hidden="true" />
              <span>API: OFFLINE</span>
            </span>
          )}

          {/* Reduce Effects Toggle */}
          <button
            type="button"
            onClick={toggleReduceEffects}
            className={`inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs border font-label text-label-sm transition-colors duration-state-change ${
              reduceEffects
                ? "bg-secondary-container border-secondary text-on-secondary-container"
                : "bg-surface-container border-outline text-on-surface-variant hover:text-on-surface"
            }`}
            title="Toggle terminal animations and scanline overlays"
          >
            <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">
              {reduceEffects ? "Effects: OFF" : "Reduce effects"}
            </span>
          </button>

          {/* Shortcuts Help Button */}
          <button
            type="button"
            onClick={onOpenShortcuts}
            aria-label="Help and keyboard shortcuts"
            className="inline-flex items-center justify-center w-7 h-7 rounded-xs bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors duration-state-change focus:outline-none focus:ring-1 focus:ring-primary"
          >
            ?
          </button>

          {/* User Account / Session Chip & Logout */}
          {user ? (
            <div className="flex items-center gap-1.5 pl-1.5 border-l border-outline-variant">
              <span className="hidden md:inline-flex items-center gap-1 px-2 py-1 rounded-xs bg-surface-container border border-outline font-label text-label-xs text-on-surface-variant">
                <User className="h-3 w-3 text-primary" />
                <span className="font-semibold text-on-surface">{user.role}</span>
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="p-1.5 rounded-xs bg-surface-container border border-outline hover:border-error text-on-surface-variant hover:text-error transition-colors"
                title="Log out"
                aria-label="Log out"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xs bg-primary text-on-primary font-label text-label-xs font-semibold hover:bg-primary/90"
            >
              Sign In
            </Link>
          )}
        </div>
      </header>

      {/* Data Labels Legend Popover */}
      {legendOpen && (
        <div
          ref={legendRef}
          role="dialog"
          aria-label="Data Provenance Legend"
          className="fixed right-6 top-16 z-50 w-84 bg-surface-container border border-outline rounded-sm p-gutter-lg shadow-2xl animate-in fade-in zoom-in-95 duration-surface-enter"
        >
          <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm mb-gutter-sm">
            <span className="font-label text-label-md text-on-surface font-semibold">
              Data Provenance Legend
            </span>
            <button
              type="button"
              onClick={() => setLegendOpen(false)}
              className="text-on-surface-variant hover:text-on-surface font-label text-label-sm"
              aria-label="Close legend popover"
            >
              [x]
            </button>
          </div>
          <div className="flex flex-col gap-gutter-sm font-label text-label-sm">
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-secondary-container text-on-secondary-container border border-secondary text-[10px] font-semibold">
                OBSERVED
              </span>
              <span className="text-on-surface-variant text-[11px]">Direct telemetry / scan</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-primary-container text-on-primary-container border border-primary text-[10px] font-semibold">
                USER_PROVIDED
              </span>
              <span className="text-on-surface-variant text-[11px]">Analyst-entered input</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-tertiary-container text-on-tertiary-container border border-tertiary text-[10px] font-semibold">
                PREDICTED
              </span>
              <span className="text-on-surface-variant text-[11px]">ML demo estimate</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-warning-container text-on-warning-container border border-warning text-[10px] font-semibold">
                SYNTHETIC
              </span>
              <span className="text-on-surface-variant text-[11px]">Placeholder / seeded</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-surface-container-high text-on-surface border border-outline text-[10px] font-semibold">
                IMPORTED
              </span>
              <span className="text-on-surface-variant text-[11px]">CSV / JSON upload</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="px-gutter-xs py-0.5 rounded-xs bg-surface-dim text-on-surface-variant border border-outline text-[10px] font-semibold">
                SIMULATED
              </span>
              <span className="text-on-surface-variant text-[11px]">Monte Carlo output</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
