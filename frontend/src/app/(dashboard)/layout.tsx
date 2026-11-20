"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { Disclaimer } from "@/components/layout/Disclaimer";
import { Footer } from "@/components/layout/Footer";
import { CommandPalette } from "@/components/layout/CommandPalette";
import { ShortcutsDialog } from "@/components/layout/ShortcutsDialog";
import { getOverviewDashboard, getExecutiveDashboard } from "@/lib/api/dashboard";
import { listDatasets } from "@/lib/api/data";
import { apiClient } from "@/lib/api/client";
import { DataLabel } from "@/lib/types/api";
import { useAuth } from "@/lib/auth-context";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { user } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);

  // Health and Session State
  const [apiOnline, setApiOnline] = useState(true);
  const [assessmentId, setAssessmentId] = useState<number | null>(null);
  const [assessmentTimestamp, setAssessmentTimestamp] = useState<string | null>(null);
  const [assessmentAge, setAssessmentAge] = useState<string | null>(null);
  const [latestDatasetVersion, setLatestDatasetVersion] = useState<string | number | null>(null);
  const [latestDatasetLabel, setLatestDatasetLabel] = useState<DataLabel | string | null>(null);
  const [sessionMeta, setSessionMeta] = useState<{
    seed?: number | string | null;
    iterations?: number | null;
    currency?: string | null;
  }>({
    seed: null,
    iterations: null,
    currency: null,
  });

  // Fetch API Health & Assessment Telemetry
  const refreshMeta = useCallback(async () => {
    // 1. Health check
    try {
      await apiClient<{ status: string }>("api/health", { method: "GET" }, 5000);
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    }

    // 2. Overview / Assessment Metadata
    try {
      const [overview, exec, datasets] = await Promise.allSettled([
        getOverviewDashboard(),
        getExecutiveDashboard(),
        listDatasets(),
      ]);

      if (exec.status === "fulfilled" && exec.value) {
        const ed = exec.value;
        setAssessmentId(ed.assessment_id ?? null);
        if (ed.assessment_timestamp) {
          setAssessmentTimestamp(ed.assessment_timestamp);
          const diffMs = Date.now() - new Date(ed.assessment_timestamp).getTime();
          const hours = Math.floor(diffMs / (1000 * 60 * 60));
          if (hours < 1) {
            setAssessmentAge(`${Math.max(1, Math.floor(diffMs / (1000 * 60)))}m`);
          } else if (hours < 24) {
            setAssessmentAge(`${hours}h`);
          } else {
            setAssessmentAge(`${Math.floor(hours / 24)}d`);
          }
        }
        setSessionMeta((prev) => ({
          ...prev,
          currency: ed.metrics?.baseline_eal?.unit?.includes("INR")
            ? "INR (₹)"
            : ed.metrics?.baseline_eal?.unit || null,
        }));
      } else if (overview.status === "fulfilled" && overview.value) {
        const od = overview.value;
        setAssessmentId(od.risk_quantification?.latest_assessment_id ?? null);
        if (od.timestamp) {
          setAssessmentTimestamp(od.timestamp);
        }
      }

      // 3. Latest Dataset Metadata
      if (datasets.status === "fulfilled" && datasets.value && datasets.value.length > 0) {
        const sorted = [...datasets.value].sort(
          (a, b) => new Date(b.imported_at).getTime() - new Date(a.imported_at).getTime()
        );
        const latest = sorted[0];
        setLatestDatasetVersion(latest.dataset_version);
        setLatestDatasetLabel(latest.data_label);
      }
    } catch {
      // Soft failure; leave fallbacks intact
    }
  }, []);

  useEffect(() => {
    let ignore = false;
    void Promise.resolve().then(() => {
      if (!ignore) void refreshMeta();
    });
    const interval = setInterval(() => {
      if (!ignore) void refreshMeta();
    }, 60000); // 1-minute telemetry poll
    return () => {
      ignore = true;
      clearInterval(interval);
    };
  }, [refreshMeta]);

  // Global Keyboard Navigation (g <key>, Ctrl+K, ?)
  useEffect(() => {
    let gPressed = false;
    let gTimeout: NodeJS.Timeout | null = null;

    function handleKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      const isTyping =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);

      if (isTyping) return;

      if (e.key === "Escape") {
        setCommandOpen(false);
        setShortcutsOpen(false);
        return;
      }

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
        return;
      }

      if (e.key === "?" && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        setShortcutsOpen((prev) => !prev);
        return;
      }

      if (e.key.toLowerCase() === "e" && !e.ctrlKey && !e.metaKey && !gPressed) {
        const body = document.body;
        const current = body.classList.contains("reduce-effects");
        body.classList.toggle("reduce-effects", !current);
        try {
          localStorage.setItem("cyberrisk_reduce_effects", String(!current));
        } catch {
          // Storage access safety
        }
        return;
      }

      if (e.key.toLowerCase() === "g" && !gPressed) {
        gPressed = true;
        if (gTimeout) clearTimeout(gTimeout);
        gTimeout = setTimeout(() => {
          gPressed = false;
        }, 1200);
        return;
      }

      if (gPressed) {
        gPressed = false;
        if (gTimeout) clearTimeout(gTimeout);
        const key = e.key.toLowerCase();
        const routes: Record<string, string> = {
          o: "/overview",
          a: "/assets",
          v: "/vulnerabilities",
          r: "/risk-analysis",
          s: "/scenarios",
          i: "/investments",
          d: "/data-sources",
          m: "/governance",
          h: "/history",
          p: "/reports",
          "?": "/methodology",
        };
        if (routes[key]) {
          e.preventDefault();
          router.push(routes[key]);
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      if (gTimeout) clearTimeout(gTimeout);
    };
  }, [router]);

  return (
    <div className="flex flex-col min-h-screen bg-surface text-on-surface">
      {/* 1. Persistent Top Disclaimer Bar */}
      <Disclaimer />

      {/* 2. Header */}
      <Header
        onMenuToggle={() => setSidebarOpen((prev) => !prev)}
        onOpenCommand={() => setCommandOpen(true)}
        onOpenShortcuts={() => setShortcutsOpen(true)}
        assessmentId={assessmentId}
        assessmentTimestamp={assessmentTimestamp}
        apiOnline={apiOnline}
      />

      {/* 3. Main Workspace with Left Sidebar */}
      <div className="flex flex-1 min-h-0">
        <Sidebar
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
          sessionMeta={sessionMeta}
          userRole={user?.role}
        />

        <main id="main-content" className="flex-1 flex flex-col p-gutter-lg sm:p-gutter-xl min-w-0 overflow-y-auto">
          {children}
        </main>
      </div>

      {/* 4. Terminal Status Footer Line */}
      <Footer
        apiOnline={apiOnline}
        latestDatasetVersion={latestDatasetVersion}
        latestDatasetLabel={latestDatasetLabel}
        assessmentId={assessmentId}
        assessmentAge={assessmentAge}
        onOpenShortcuts={() => setShortcutsOpen(true)}
      />

      {/* 5. Modals & Dialogs */}
      <CommandPalette
        isOpen={commandOpen}
        onClose={() => setCommandOpen(false)}
        onToggleReduceEffects={() => {
          const body = document.body;
          const current = body.classList.contains("reduce-effects");
          body.classList.toggle("reduce-effects", !current);
          try {
            localStorage.setItem("cyberrisk_reduce_effects", String(!current));
          } catch {
            // Storage access safety
          }
        }}
      />

      <ShortcutsDialog
        isOpen={shortcutsOpen}
        onClose={() => setShortcutsOpen(false)}
      />
    </div>
  );
}
