"use client";

import React, { useState, useEffect } from "react";
import {
  FileText,
  FileSpreadsheet,
  AlertCircle,
  CheckCircle2,
  Info,
} from "lucide-react";
import { exportReportCsv, exportReportPdf } from "@/lib/api/reports";
import { getAssessmentsHistory, AssessmentRecordItem } from "@/lib/api/history";
import { formatINR } from "@/lib/format";

interface ExportHistoryItem {
  id: string;
  filename: string;
  format: "PDF" | "CSV";
  timestamp: string;
}

export default function ReportsPage() {
  const [reportTitle] = useState("Cyber Risk Quantification & Remediation Report");
  const [downloadingCsv, setDownloadingCsv] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [latestAssessment, setLatestAssessment] = useState<AssessmentRecordItem | null>(null);

  // Section checkboxes
  const [includeExecutive, setIncludeExecutive] = useState(true);
  const [includeExposures, setIncludeExposures] = useState(true);
  const [includeControls, setIncludeControls] = useState(true);
  const [includeGovernance, setIncludeGovernance] = useState(true);

  // Export history in local session
  const [exports, setExports] = useState<ExportHistoryItem[]>([]);

  useEffect(() => {
    let ignore = false;
    async function loadLatest() {
      try {
        const history = await getAssessmentsHistory();
        if (!ignore && Array.isArray(history) && history.length > 0) {
          setLatestAssessment(history[history.length - 1]);
        }
      } catch {
        // Fallback gracefully
      }
    }
    void loadLatest();
    return () => {
      ignore = true;
    };
  }, []);

  const handleDownloadCsv = async () => {
    setDownloadingCsv(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const payload: { title: string; assessment?: Record<string, unknown> } = { title: reportTitle };
      if (latestAssessment) {
        payload.assessment = {
          ...latestAssessment,
          data_label: "observed_historical",
        };
      }
      const blob = await exportReportCsv(payload);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      const filename = `cyber_risk_audit_${Date.now()}.csv`;
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      setStatusMessage("Audit CSV exported successfully with quantitative metrics.");
      setExports((prev) => [
        {
          id: String(Date.now()),
          filename,
          format: "CSV",
          timestamp: new Date().toLocaleTimeString(),
        },
        ...prev,
      ]);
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
      const payload: { title: string; assessment?: Record<string, unknown> } = { title: reportTitle };
      if (latestAssessment) {
        payload.assessment = {
          ...latestAssessment,
          data_label: "observed_historical",
        };
      }
      const blob = await exportReportPdf(payload);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      const filename = `cyber_risk_executive_report_${Date.now()}.pdf`;
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      setStatusMessage("Executive PDF report generated and downloaded.");
      setExports((prev) => [
        {
          id: String(Date.now()),
          filename,
          format: "PDF",
          timestamp: new Date().toLocaleTimeString(),
        },
        ...prev,
      ]);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "PDF export failed";
      setErrorMessage(msg);
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title */}
      <div className="border-b border-outline pb-gutter-md">
        <h1 className="font-headline text-headline-lg text-on-surface">Report Generator &amp; Export</h1>
        <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
          Produce audit-ready financial risk documentation and remediation packages in PDF and CSV format.
        </p>
      </div>

      {statusMessage && (
        <div className="bg-primary-container/40 border border-primary text-on-primary-container p-gutter-md rounded-xs flex items-center gap-gutter-sm font-label text-label-sm">
          <CheckCircle2 className="h-4 w-4 text-primary shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div className="bg-error-container/40 border border-error text-on-error-container p-gutter-md rounded-xs flex items-center gap-gutter-sm font-label text-label-sm">
          <AlertCircle className="h-4 w-4 text-error shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      <main className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-xl items-start">
        {/* Report Builder */}
        <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-lg">
          <div>
            <h2 className="font-headline text-headline-md text-on-surface">Report Builder</h2>
            <p className="font-label text-label-sm text-on-surface-variant mt-0.5">
              Select sections and export format for executive or compliance submission
            </p>
          </div>

          <div className="flex flex-col gap-gutter-sm font-label text-label-sm">
            <span className="text-on-surface-variant uppercase text-label-xs font-semibold">
              Include Document Sections
            </span>
            <label className="flex items-center gap-gutter-sm cursor-pointer hover:text-on-surface">
              <input
                type="checkbox"
                checked={includeExecutive}
                onChange={(e) => setIncludeExecutive(e.target.checked)}
                className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0"
              />
              <span>Executive Financial Summary (EAL, VaR, CVaR, ROSI)</span>
            </label>
            <label className="flex items-center gap-gutter-sm cursor-pointer hover:text-on-surface">
              <input
                type="checkbox"
                checked={includeExposures}
                onChange={(e) => setIncludeExposures(e.target.checked)}
                className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0"
              />
              <span>Top Exposures &amp; KEV Prioritization</span>
            </label>
            <label className="flex items-center gap-gutter-sm cursor-pointer hover:text-on-surface">
              <input
                type="checkbox"
                checked={includeControls}
                onChange={(e) => setIncludeControls(e.target.checked)}
                className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0"
              />
              <span>Recommended Control Portfolio (Pending Human Review)</span>
            </label>
            <label className="flex items-center gap-gutter-sm cursor-pointer hover:text-on-surface">
              <input
                type="checkbox"
                checked={includeGovernance}
                onChange={(e) => setIncludeGovernance(e.target.checked)}
                className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0"
              />
              <span>NIST CSF 2.0 Governance Mapping</span>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-md pt-gutter-sm border-t border-outline-variant">
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
              className="px-gutter-lg py-gutter-sm rounded-xs bg-primary text-on-primary font-label text-label-md border border-primary hover:bg-primary/90 transition-colors disabled:opacity-50 font-bold flex items-center gap-2"
            >
              <FileText className="h-4 w-4" />
              <span>{downloadingPdf ? "$ generating..." : "$ export pdf"}</span>
            </button>
            <button
              type="button"
              onClick={handleDownloadCsv}
              disabled={downloadingCsv}
              className="px-gutter-lg py-gutter-sm rounded-xs bg-surface-container border border-outline hover:border-secondary text-on-surface font-label text-label-md transition-colors disabled:opacity-50 font-bold flex items-center gap-2"
            >
              <FileSpreadsheet className="h-4 w-4 text-secondary" />
              <span>{downloadingCsv ? "$ exporting..." : "$ export csv"}</span>
            </button>
          </div>
        </section>

        {/* Preview Card & History */}
        <div className="flex flex-col gap-gutter-lg">
          <section className="bg-surface-container border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
            <div className="flex justify-between items-center border-b border-outline-variant pb-gutter-sm font-label text-label-sm">
              <span className="text-primary font-bold">PREVIEW · EXECUTIVE_BRIEF</span>
              <span className="text-on-surface-variant font-mono">
                {latestAssessment ? `RUN-#${latestAssessment.id}` : "NO RECORDED RUN"}
              </span>
            </div>

            <div className="font-label text-label-sm text-on-surface flex flex-col gap-gutter-sm">
              {latestAssessment ? (
                <div className="space-y-1">
                  <div>
                    <span className="text-on-surface-variant">Residual EAL: </span>
                    <strong className="text-primary font-mono">{formatINR(latestAssessment.eal)}</strong>
                  </div>
                  <div>
                    <span className="text-on-surface-variant">VaR-95%: </span>
                    <strong className="text-warning font-mono">{formatINR(latestAssessment.var_95)}</strong>
                  </div>
                  <div>
                    <span className="text-on-surface-variant">CVaR-95%: </span>
                    <strong className="text-error font-mono">{formatINR(latestAssessment.cvar_95)}</strong>
                  </div>
                </div>
              ) : (
                <p className="text-on-surface-variant">No baseline assessment run recorded yet.</p>
              )}

              <div className="bg-warning-container/30 border border-warning rounded-xs p-gutter-sm font-label text-label-xs text-on-warning-container mt-2">
                Disclaimer: All risk, financial, optimization and framework-coverage outputs are estimates requiring qualified human review.
              </div>
            </div>
          </section>

          {/* Export History */}
          <section className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col">
            <div className="px-gutter-lg py-gutter-md border-b border-outline font-title text-title-md text-on-surface">
              Session Export History
            </div>
            {exports.length === 0 ? (
              <div className="p-gutter-md text-center font-label text-label-sm text-on-surface-variant">
                No reports exported in this session yet.
              </div>
            ) : (
              <div className="divide-y divide-outline-variant font-label text-label-sm">
                {exports.map((item) => (
                  <div key={item.id} className="px-gutter-lg py-gutter-sm flex items-center justify-between">
                    <span className="text-on-surface font-mono text-[11px]">{item.filename}</span>
                    <span className="text-on-surface-variant text-[11px]">{item.timestamp}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </main>

      {/* Audit Notice */}
      <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex items-start gap-gutter-sm font-label text-label-sm">
        <Info className="h-4 w-4 text-secondary shrink-0 mt-0.5" />
        <div className="text-on-surface-variant space-y-0.5">
          <span className="font-bold text-on-surface block">Export Governance (PRD FR-34)</span>
          <p>
            Exported PDFs and CSVs carry metadata identifiers matching the active simulation dataset and model configuration to guarantee regulatory audit reproducibility.
          </p>
        </div>
      </div>
    </div>
  );
}
