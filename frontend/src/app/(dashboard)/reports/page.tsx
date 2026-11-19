"use client";

import React, { useState } from "react";
import {
  FileSpreadsheet,
  FileText,
  Download,
  CheckCircle2,
  AlertCircle,
  FileCheck,
  Shield,
  Layers,
  Info,
} from "lucide-react";
import { exportReportCsv, exportReportPdf } from "@/lib/api/reports";
import { StateView } from "@/components/status/StateView";

export default function ReportsPage() {
  const [title, setTitle] = useState("Cyber Risk Quantification & Investment Optimization Report");
  const [downloadingCsv, setDownloadingCsv] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleDownloadCsv = async () => {
    setDownloadingCsv(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const blob = await exportReportCsv({ title });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cyber_risk_assessment_${Date.now()}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      setStatusMessage("Audit CSV exported successfully.");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "CSV export failed";
      setErrorMessage(msg);
    } finally {
      setDownloadingCsv(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const blob = await exportReportPdf({ title });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cyber_risk_executive_report_${Date.now()}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      setStatusMessage("Executive PDF report generated and downloaded.");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "PDF export failed";
      setErrorMessage(msg);
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200 dark:border-slate-800 pb-5">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Reports & Export Center
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Export formal executive summaries, quantitative findings, and audit evidence in PDF and CSV formats (FR-18).
        </p>
      </div>

      {statusMessage && (
        <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 flex items-center gap-3 text-xs text-emerald-800 dark:text-emerald-300">
          <CheckCircle2 className="h-5 w-5 text-emerald-500 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 flex items-center gap-3 text-xs text-rose-800 dark:text-rose-300">
          <AlertCircle className="h-5 w-5 text-rose-500 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Configuration Card */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs">
        <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-3">
          Document Configuration
        </h2>
        <div>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
            Report Document Title
          </label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full max-w-xl px-3 py-2 text-xs rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100"
          />
        </div>
      </div>

      {/* Export Options Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* PDF Card */}
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-lg bg-rose-100 dark:bg-rose-950/70 text-rose-600 dark:text-rose-400">
                <FileText className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-semibold text-slate-900 dark:text-white text-sm">
                  Executive PDF Risk Assessment
                </h3>
                <span className="text-xs text-slate-500">Board-ready visual document</span>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-400">
              Includes executive risk summary, baseline vs residual EAL, VaR-95% tail risk, budget optimization recommendations, and NIST CSF 2.0 governance gap breakdown.
            </p>

            <ul className="text-xs text-slate-500 space-y-1.5 pt-2">
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Mathematical formulas & simulation parameters
              </li>
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Selected controls portfolio & ROSI calculation
              </li>
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Methodology limitations & epistemic boundary notes
              </li>
            </ul>
          </div>

          <div className="pt-6">
            <button
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-semibold rounded-lg bg-rose-600 hover:bg-rose-500 text-white shadow-md disabled:opacity-50 transition-colors"
            >
              <Download className={`h-4 w-4 ${downloadingPdf ? "animate-spin" : ""}`} />
              {downloadingPdf ? "Compiling PDF via ReportLab..." : "Download Executive PDF"}
            </button>
          </div>
        </div>

        {/* CSV Card */}
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6 shadow-2xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-lg bg-emerald-100 dark:bg-emerald-950/70 text-emerald-600 dark:text-emerald-400">
                <FileSpreadsheet className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-semibold text-slate-900 dark:text-white text-sm">
                  Comprehensive Audit CSV Export
                </h3>
                <span className="text-xs text-slate-500">Machine-readable data export</span>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-400">
              Raw tabular dataset export including simulation iteration outputs, full control portfolio parameters, asset exposure values, and data provenance audit tags.
            </p>

            <ul className="text-xs text-slate-500 space-y-1.5 pt-2">
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Full asset replacement & criticality records
              </li>
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Vulnerability findings with CVSS & CISA KEV tags
              </li>
              <li className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Optimization decision variables & residual calculations
              </li>
            </ul>
          </div>

          <div className="pt-6">
            <button
              onClick={handleDownloadCsv}
              disabled={downloadingCsv}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-semibold rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white shadow-md disabled:opacity-50 transition-colors"
            >
              <Download className={`h-4 w-4 ${downloadingCsv ? "animate-spin" : ""}`} />
              {downloadingCsv ? "Generating CSV..." : "Download Comprehensive CSV"}
            </button>
          </div>
        </div>
      </div>

      {/* Provenance and Disclaimer Note */}
      <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex items-start gap-3">
        <Info className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-600 dark:text-slate-400">
          <span className="font-semibold text-slate-900 dark:text-slate-200 block mb-0.5">
            Auditability & Export Guarantee (PRD Section 11)
          </span>
          All exported reports include dataset hashes, RNG simulation seeds, modeling assumptions, and explicit provenance tags distinguishing observed organizational telemetry from synthetic demonstration inputs.
        </div>
      </div>
    </div>
  );
}
