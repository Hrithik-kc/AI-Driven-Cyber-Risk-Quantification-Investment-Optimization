"use client";

import React, { useEffect, useState } from "react";
import {
  RefreshCw,
} from "lucide-react";
import {
  listMethodologySections,
  getMethodologySection,
} from "@/lib/api/methodology";

export default function MethodologyPage() {
  const [, setSections] = useState<unknown[]>([]);
  const [activeSectionKey, setActiveSectionKey] = useState<string>("formulas");
  const [dynamicContent, setDynamicContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        const cat = await listMethodologySections();
        if (!ignore && cat.sections && cat.sections.length > 0) {
          setSections(cat.sections);
          const firstKey = cat.sections[0].section_key;
          setActiveSectionKey(firstKey);
          const detail = await getMethodologySection(firstKey);
          if (!ignore) {
            setDynamicContent(detail.content_markdown || detail.content || null);
          }
        }
      } catch {
        // Fallback to static structured documentation
      }
    }
    void init();
    return () => {
      ignore = true;
    };
  }, []);

  const handleSelectSection = async (key: string) => {
    setActiveSectionKey(key);
    setLoading(true);
    try {
      const detail = await getMethodologySection(key);
      setDynamicContent(detail.content_markdown || detail.content || null);
    } catch {
      setDynamicContent(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title */}
      <div className="border-b border-outline pb-gutter-md">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Methodology, Assumptions &amp; Epistemic Boundaries
        </h1>
        <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
          Peer-reviewable specifications of financial risk equations, Monte Carlo convergence, and mathematical limitations (PRD Section 5 &amp; FR-20).
        </p>
      </div>

      <main className="grid grid-cols-1 lg:grid-cols-4 gap-gutter-xl items-start">
        {/* Side TOC Navigation */}
        <aside className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg font-label text-label-sm flex flex-col gap-gutter-xs lg:sticky lg:top-20">
          <div className="text-primary uppercase font-bold text-label-xs mb-gutter-xs">
            Documentation Index
          </div>

          <a
            href="#formulas"
            onClick={() => void handleSelectSection("formulas")}
            className={`py-gutter-xs px-gutter-sm rounded-xs transition-colors ${
              activeSectionKey === "formulas"
                ? "bg-primary-container text-on-primary-container font-bold"
                : "text-on-surface hover:text-primary"
            }`}
          >
            1. Financial Formulas
          </a>

          <a
            href="#assumptions"
            onClick={() => void handleSelectSection("assumptions")}
            className={`py-gutter-xs px-gutter-sm rounded-xs transition-colors ${
              activeSectionKey === "assumptions"
                ? "bg-primary-container text-on-primary-container font-bold"
                : "text-on-surface-variant hover:text-primary"
            }`}
          >
            2. Modeling Assumptions
          </a>

          <a
            href="#limitations"
            onClick={() => void handleSelectSection("limitations")}
            className={`py-gutter-xs px-gutter-sm rounded-xs transition-colors ${
              activeSectionKey === "limitations"
                ? "bg-primary-container text-on-primary-container font-bold"
                : "text-on-surface-variant hover:text-primary"
            }`}
          >
            3. Limitations &amp; Boundaries
          </a>

          <a
            href="#maturity"
            className="text-on-surface-variant hover:text-primary py-gutter-xs px-gutter-sm rounded-xs transition-colors"
          >
            4. Control Maturity Scale
          </a>
        </aside>

        {/* Documentation Content Body */}
        <div className="lg:col-span-3 flex flex-col gap-gutter-xl">
          {/* Dynamic API Content when available */}
          {dynamicContent && (
            <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm">
              <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-xs">
                <span className="text-primary font-bold font-label text-label-sm uppercase">
                  API Specification: {activeSectionKey}
                </span>
                {loading && <RefreshCw className="h-3.5 w-3.5 text-primary animate-spin" />}
              </div>
              <div className="prose prose-invert max-w-none font-body text-body-sm text-on-surface whitespace-pre-line leading-relaxed">
                {dynamicContent}
              </div>
            </section>
          )}

          {/* Section 1: Financial Risk Formulas */}
          <section
            id="formulas"
            className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
          >
            <h2 className="font-headline text-headline-md text-on-surface">1. Financial Risk Formulas</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              The platform executes Monte Carlo simulations combining annual threat event counts with loss magnitude draws.
            </p>

            <div className="bg-surface-dim border border-outline-variant rounded-xs p-gutter-md font-label text-label-sm flex flex-col gap-gutter-sm">
              <div className="flex items-baseline justify-between border-b border-outline-variant/60 pb-gutter-xs">
                <span className="text-primary font-bold">Annual Expected Loss (EAL):</span>
                <span className="font-mono text-on-surface text-label-sm">EAL = (1/N) × ∑ Loss_i</span>
              </div>
              <div className="flex items-baseline justify-between border-b border-outline-variant/60 pb-gutter-xs">
                <span className="text-warning font-bold">Value-at-Risk 95% (VaR-95):</span>
                <span className="font-mono text-on-surface text-label-sm">VaR_95 = Quantile_0.95(Loss_1..N)</span>
              </div>
              <div className="flex items-baseline justify-between border-b border-outline-variant/60 pb-gutter-xs">
                <span className="text-error font-bold">Conditional VaR 95% (CVaR-95):</span>
                <span className="font-mono text-on-surface text-label-sm">CVaR_95 = E[Loss_i | Loss_i ≥ VaR_95]</span>
              </div>
              <div className="flex items-baseline justify-between">
                <span className="text-secondary font-bold">Return on Security Investment:</span>
                <span className="font-mono text-on-surface text-label-sm">ROSI = (ΔEAL − Cost) / Cost</span>
              </div>
            </div>
          </section>

          {/* Section 2: Modeling Assumptions */}
          <section
            id="assumptions"
            className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md"
          >
            <h2 className="font-headline text-headline-md text-on-surface">2. Modeling Assumptions</h2>
            <div className="space-y-gutter-sm font-body text-body-sm text-on-surface-variant">
              <p>
                <strong>Frequency Distribution:</strong> Threat events follow a Poisson process parameterized by Loss Event Frequency (LEF), representing independent arrival of security incidents across the evaluation horizon.
              </p>
              <p>
                <strong>Severity Distribution:</strong> Financial losses per realized event follow a two-parameter Lognormal distribution ($\mu, \sigma$), capturing heavy-tailed catastrophic impacts characteristic of enterprise breaches.
              </p>
              <p>
                <strong>Allocation Hierarchy:</strong> Baseline and residual EAL are distributed across business services and individual assets in direct proportion to replacement value and asset criticality weighting.
              </p>
            </div>
          </section>

          {/* Section 3: Limitations & Non-Claims */}
          <section
            id="limitations"
            className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-sm"
          >
            <h2 className="font-headline text-headline-md text-on-surface">3. Limitations &amp; Non-Claims</h2>
            <div className="bg-warning-container/30 border border-warning rounded-xs p-gutter-md font-label text-label-sm text-on-warning-container">
              <strong>Statutory Decision-Support Notice:</strong> CyberRisk Terminal is an internal quantification and decision-support tool. It is not an actuarial warranty, insurance policy underwriting model, formal regulatory compliance certification, or automated control enforcement engine.
            </div>
            <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
              All outputs require review and contextual validation by qualified cybersecurity and risk engineering personnel.
            </p>
          </section>

          {/* Section 4: Control Maturity Scale */}
          <section
            id="maturity"
            className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col"
          >
            <div className="px-gutter-lg py-gutter-md border-b border-outline font-title text-title-md text-on-surface">
              4. Security Control Maturity Scale
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse font-label text-label-sm">
                <thead className="bg-surface-container border-b border-outline text-on-surface-variant uppercase text-label-xs">
                  <tr>
                    <th className="px-gutter-md py-gutter-sm">Level</th>
                    <th className="px-gutter-md py-gutter-sm">Implementation Characteristics</th>
                    <th className="px-gutter-md py-gutter-sm text-right">Est. Efficacy</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant tabular-nums">
                  <tr>
                    <td className="px-gutter-md py-gutter-md text-error font-bold">L1 · Ad-hoc</td>
                    <td className="px-gutter-md py-gutter-md text-on-surface">Manual, unstandardized, undocumented procedures</td>
                    <td className="px-gutter-md py-gutter-md text-right font-mono">15%</td>
                  </tr>
                  <tr>
                    <td className="px-gutter-md py-gutter-md text-warning font-bold">L2 · Repeatable</td>
                    <td className="px-gutter-md py-gutter-md text-on-surface">Partially automated, documented, periodic review</td>
                    <td className="px-gutter-md py-gutter-md text-right font-mono">40%</td>
                  </tr>
                  <tr>
                    <td className="px-gutter-md py-gutter-md text-secondary font-bold">L3 · Defined</td>
                    <td className="px-gutter-md py-gutter-md text-on-surface">Enforced across critical tier assets, monitored telemetry</td>
                    <td className="px-gutter-md py-gutter-md text-right font-mono">70%</td>
                  </tr>
                  <tr>
                    <td className="px-gutter-md py-gutter-md text-primary font-bold">L4 · Verified</td>
                    <td className="px-gutter-md py-gutter-md text-on-surface">Continuous validation, telemetry integration, automated testing</td>
                    <td className="px-gutter-md py-gutter-md text-right font-mono">88%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
