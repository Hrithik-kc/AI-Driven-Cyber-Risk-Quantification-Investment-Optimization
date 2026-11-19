"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  BookOpen,
  Calculator,
  Compass,
  AlertTriangle,
  Info,
  CheckCircle2,
  Layers,
} from "lucide-react";
import {
  listMethodologySections,
  getMethodologySection,
  MethodologySectionMeta,
} from "@/lib/api/methodology";
import { StateView } from "@/components/status/StateView";

export default function MethodologyPage() {
  const [sections, setSections] = useState<MethodologySectionMeta[]>([]);
  const [activeSectionKey, setActiveSectionKey] = useState<string>("formulas");
  const [sectionContent, setSectionContent] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchSections = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const cat = await listMethodologySections();
      setSections(cat.sections || []);
      if (cat.sections && cat.sections.length > 0) {
        const firstKey = cat.sections[0].section_key;
        setActiveSectionKey(firstKey);
        const detail = await getMethodologySection(firstKey);
        setSectionContent(detail.content);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load methodology catalog";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSections();
  }, [fetchSections]);

  const handleSelectSection = async (key: string) => {
    setActiveSectionKey(key);
    setLoading(true);
    try {
      const detail = await getMethodologySection(key);
      setSectionContent(detail.content);
    } catch (err) {
      console.error("Failed to load section detail", err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200 dark:border-slate-800 pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Methodology, Assumptions & Limitations
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Peer-reviewable documentation of quantitative loss equations, statistical distributions, and epistemic boundaries (FR-20).
        </p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 space-x-4">
        {sections.map((sec) => {
          const isActive = activeSectionKey === sec.section_key;
          return (
            <button
              key={sec.section_key}
              onClick={() => handleSelectSection(sec.section_key)}
              className={`pb-3 text-xs font-semibold border-b-2 transition-colors ${
                isActive
                  ? "border-indigo-600 text-indigo-600 dark:text-indigo-400"
                  : "border-transparent text-slate-500 hover:text-slate-700 dark:hover:text-slate-300"
              }`}
            >
              {sec.title}
            </button>
          );
        })}
      </div>

      {loading ? (
        <StateView state="loading" message="Loading methodology specifications..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchSections} />
      ) : (
        <div className="space-y-6">
          {/* Main Content Box */}
          <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-8 shadow-2xs">
            <article className="prose dark:prose-invert max-w-none text-xs sm:text-sm text-slate-700 dark:text-slate-300 space-y-4 whitespace-pre-wrap font-sans">
              {sectionContent}
            </article>
          </div>

          {/* Decision-Support Disclaimer Box */}
          <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900/60 flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
            <div className="text-xs text-amber-800 dark:text-amber-300 space-y-1">
              <p className="font-semibold">
                Decision-Support Boundary & Safety Disclaimer
              </p>
              <p>
                All quantitative figures (EAL, VaR, CVaR, ROSI) produced by this platform are computational approximations designed to assist human risk officers and budget allocators. They do not constitute formal insurance guarantees, actuary-certified loss assurances, or autonomous control deployment.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
