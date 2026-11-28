"use client";

import React, { useState, useEffect, useRef, useId } from "react";
import { useRouter } from "next/navigation";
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
  EyeOff,
  CornerDownLeft,
} from "lucide-react";

interface CommandItem {
  id: string;
  label: string;
  hint: string;
  href?: string;
  action?: () => void;
  icon: React.ComponentType<{ className?: string }>;
  keywords: string[];
}

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onToggleReduceEffects?: () => void;
}

export function CommandPalette({
  isOpen,
  onClose,
  onToggleReduceEffects,
}: CommandPaletteProps) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const dialogId = useId();

  const items: CommandItem[] = [
    {
      id: "overview",
      label: "$ jump to Overview",
      hint: "g o",
      href: "/overview",
      icon: LayoutDashboard,
      keywords: ["overview", "dashboard", "executive", "technical", "kpi"],
    },
    {
      id: "assets",
      label: "$ jump to Assets",
      hint: "g a",
      href: "/assets",
      icon: Server,
      keywords: ["assets", "inventory", "servers", "databases", "hosts"],
    },
    {
      id: "vulnerabilities",
      label: "$ jump to Vulnerabilities",
      hint: "g v",
      href: "/vulnerabilities",
      icon: Bug,
      keywords: ["vulnerabilities", "cve", "kev", "cvss", "exploits"],
    },
    {
      id: "risk-analysis",
      label: "$ run assessment (Monte Carlo)",
      hint: "g r",
      href: "/risk-analysis",
      icon: ChartLine,
      keywords: ["risk", "analysis", "monte carlo", "eal", "var", "cvar", "simulation"],
    },
    {
      id: "scenarios",
      label: "$ test scenarios & stress",
      hint: "g s",
      href: "/scenarios",
      icon: FlaskConical,
      keywords: ["scenarios", "stress", "testing", "presets", "frequency", "magnitude"],
    },
    {
      id: "investments",
      label: "$ optimize budget (Investments)",
      hint: "g i",
      href: "/investments",
      icon: Wallet,
      keywords: ["investments", "controls", "remediation", "budget", "rosi", "optimizer"],
    },
    {
      id: "data-sources",
      label: "$ jump to Data Sources",
      hint: "g d",
      href: "/data-sources",
      icon: Database,
      keywords: ["data", "sources", "upload", "ingestion", "csv", "adapters", "provenance"],
    },
    {
      id: "governance",
      label: "$ view Governance Mapping",
      hint: "g m",
      href: "/governance",
      icon: ShieldCheck,
      keywords: ["governance", "nist", "csf", "compliance", "categories", "gaps"],
    },
    {
      id: "history",
      label: "$ inspect Assessment History",
      hint: "g h",
      href: "/history",
      icon: History,
      keywords: ["history", "timeline", "audit", "assessments", "runs", "comparison"],
    },
    {
      id: "reports",
      label: "$ generate Reports",
      hint: "g p",
      href: "/reports",
      icon: FileText,
      keywords: ["reports", "export", "pdf", "csv", "executive"],
    },
    {
      id: "methodology",
      label: "$ open Methodology Documentation",
      hint: "g ?",
      href: "/methodology",
      icon: BookOpen,
      keywords: ["methodology", "formulas", "assumptions", "limitations", "math"],
    },
    {
      id: "reduce-effects",
      label: "$ toggle Reduce Effects",
      hint: "e",
      action: onToggleReduceEffects,
      icon: EyeOff,
      keywords: ["effects", "reduce", "scanlines", "motion", "cursor", "toggle"],
    },
  ];

  const filteredItems = items.filter((item) => {
    if (!query.trim()) return true;
    const clean = query.toLowerCase().replace(/^[>$]\s*/, "").trim();
    return (
      item.label.toLowerCase().includes(clean) ||
      item.keywords.some((k) => k.includes(clean))
    );
  });

  // Focus input on open
  useEffect(() => {
    if (isOpen) {
      const timer = setTimeout(() => {
        inputRef.current?.focus();
      }, 50);
      return () => clearTimeout(timer);
    }
  }, [isOpen]);

  const handleClose = () => {
    setQuery("");
    setSelectedIndex(0);
    onClose();
  };

  // Keyboard navigation inside palette
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev + 1) % Math.max(1, filteredItems.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev - 1 + filteredItems.length) % Math.max(1, filteredItems.length));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const selected = filteredItems[selectedIndex];
      if (selected) {
        executeItem(selected);
      }
    } else if (e.key === "Escape") {
      e.preventDefault();
      handleClose();
    }
  };

  const executeItem = (item: CommandItem) => {
    handleClose();
    if (item.action) {
      item.action();
    } else if (item.href) {
      router.push(item.href);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={`${dialogId}-title`}
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4 bg-surface/80 backdrop-blur-xs animate-in fade-in duration-surface-enter"
      onClick={handleClose}
    >
      <div
        className="w-full max-w-xl bg-surface-container border border-primary rounded-sm p-gutter-lg shadow-2xl flex flex-col gap-gutter-md animate-in zoom-in-95 duration-surface-enter"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header Bar */}
        <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm font-label text-label-sm">
          <span id={`${dialogId}-title`} className="text-primary font-semibold">
            [ COMMAND PALETTE (Ctrl+K) ]
          </span>
          <kbd className="px-gutter-xs bg-surface-dim border border-outline rounded-xs text-on-surface-variant text-[11px]">
            ESC
          </kbd>
        </div>

        {/* Command Input */}
        <div className="bg-surface-dim border border-outline rounded-xs px-gutter-md py-gutter-sm font-label text-label-md text-on-surface flex items-center gap-gutter-sm focus-within:border-primary">
          <span className="text-primary font-bold">&gt;</span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder="Type a command or jump to page..."
            className="w-full bg-transparent border-0 outline-none text-on-surface font-label text-label-md placeholder:text-on-surface-variant/60"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={filteredItems.length > 0}
            aria-controls={`${dialogId}-list`}
          />
        </div>

        {/* Command List */}
        <div
          ref={listRef}
          id={`${dialogId}-list`}
          role="listbox"
          className="flex flex-col gap-gutter-xs max-h-72 overflow-y-auto font-label text-label-sm"
        >
          {filteredItems.length === 0 ? (
            <div className="p-gutter-md text-center text-on-surface-variant font-label text-label-sm">
              No matching commands or pages found
            </div>
          ) : (
            filteredItems.map((item, idx) => {
              const isSelected = idx === selectedIndex;
              const Icon = item.icon;

              return (
                <div
                  key={item.id}
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => executeItem(item)}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`px-gutter-sm py-gutter-xs rounded-xs flex items-center justify-between cursor-pointer transition-colors duration-state-change ${
                    isSelected
                      ? "bg-primary-container text-on-primary-container font-semibold"
                      : "text-on-surface hover:bg-surface-container-high"
                  }`}
                >
                  <div className="flex items-center gap-gutter-sm">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </div>
                  <div className="flex items-center gap-gutter-sm">
                    <span
                      className={`text-label-sm ${
                        isSelected ? "text-on-primary-container opacity-90" : "text-on-surface-variant font-mono"
                      }`}
                    >
                      {item.hint}
                    </span>
                    {isSelected && <CornerDownLeft className="h-3 w-3 opacity-80" aria-hidden="true" />}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Footer Navigation Hints */}
        <div className="flex items-center justify-between border-t border-outline-variant pt-gutter-xs font-label text-[11px] text-on-surface-variant">
          <span>Navigate: ↑ / ↓</span>
          <span>Select: Enter</span>
          <span>Close: Esc</span>
        </div>
      </div>
    </div>
  );
}
