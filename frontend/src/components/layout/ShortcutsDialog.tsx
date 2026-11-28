"use client";

import React, { useEffect, useRef, useId } from "react";
import { X, Keyboard } from "lucide-react";

interface ShortcutsDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

export function ShortcutsDialog({ isOpen, onClose }: ShortcutsDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const dialogId = useId();

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onClose();
      }
    }
    if (isOpen) {
      window.addEventListener("keydown", handleKeyDown);
      return () => window.removeEventListener("keydown", handleKeyDown);
    }
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const navigationShortcuts = [
    { key: "g o", label: "Overview Dashboard" },
    { key: "g a", label: "Asset Inventory" },
    { key: "g v", label: "Vulnerabilities Prioritization" },
    { key: "g r", label: "Monte Carlo Risk Analysis" },
    { key: "g s", label: "Scenarios & Stress Tests" },
    { key: "g i", label: "Investments & Remediation" },
    { key: "g d", label: "Data Sources & Ingestion" },
    { key: "g m", label: "NIST CSF 2.0 Governance" },
    { key: "g h", label: "Assessment History Timeline" },
    { key: "g p", label: "Reports & Exports" },
    { key: "g ?", label: "Methodology & Formulas" },
  ];

  const generalShortcuts = [
    { key: "Ctrl + K", label: "Open Command Palette" },
    { key: "?", label: "Open Keyboard Shortcuts Dialog" },
    { key: "e", label: "Toggle Reduce Effects (Animations/Scanlines)" },
    { key: "Esc", label: "Close active popover / dialog" },
  ];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={`${dialogId}-title`}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-surface/80 backdrop-blur-xs animate-in fade-in duration-surface-enter"
      onClick={onClose}
    >
      <div
        ref={dialogRef}
        className="w-full max-w-lg bg-surface-container border border-outline rounded-sm p-gutter-lg shadow-2xl flex flex-col gap-gutter-md animate-in zoom-in-95 duration-surface-enter"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm font-label text-label-md">
          <div className="flex items-center gap-gutter-sm text-on-surface">
            <Keyboard className="h-4 w-4 text-primary" aria-hidden="true" />
            <h2 id={`${dialogId}-title`} className="font-semibold">
              Keyboard Shortcuts
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-on-surface-variant hover:text-on-surface rounded-xs p-1 focus:outline-none focus:ring-1 focus:ring-primary"
            aria-label="Close shortcuts dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content Columns */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-lg font-label text-label-sm">
          {/* Navigation Section */}
          <div>
            <h3 className="text-secondary uppercase text-[11px] font-bold tracking-wider mb-gutter-sm">
              [ PAGE NAVIGATION ]
            </h3>
            <div className="flex flex-col gap-gutter-xs">
              {navigationShortcuts.map((s) => (
                <div key={s.key} className="flex items-center justify-between py-0.5">
                  <span className="text-on-surface-variant text-[12px]">{s.label}</span>
                  <kbd className="px-gutter-xs bg-surface-dim border border-outline-variant rounded-xs text-on-surface font-mono text-[11px]">
                    {s.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>

          {/* General Section */}
          <div>
            <h3 className="text-primary uppercase text-[11px] font-bold tracking-wider mb-gutter-sm">
              [ GENERAL COMMANDS ]
            </h3>
            <div className="flex flex-col gap-gutter-xs">
              {generalShortcuts.map((s) => (
                <div key={s.key} className="flex items-center justify-between py-0.5">
                  <span className="text-on-surface-variant text-[12px]">{s.label}</span>
                  <kbd className="px-gutter-xs bg-surface-dim border border-outline-variant rounded-xs text-on-surface font-mono text-[11px]">
                    {s.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Notice */}
        <div className="border-t border-outline-variant pt-gutter-sm font-body text-body-sm text-on-surface-variant">
          Note: Two-key sequences like <kbd className="px-1 bg-surface-dim border border-outline rounded-xs font-mono text-[11px]">g</kbd> followed by <kbd className="px-1 bg-surface-dim border border-outline rounded-xs font-mono text-[11px]">o</kbd> jump directly to that page. Shortcuts are disabled while typing in text inputs.
        </div>
      </div>
    </div>
  );
}
