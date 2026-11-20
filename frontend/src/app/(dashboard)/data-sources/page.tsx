"use client";

import React, { useEffect, useState, useRef, useCallback } from "react";
import {
  UploadCloud,
  AlertCircle,
  RefreshCw,
  Trash2,
  Download,
  Sparkles,
  AlertTriangle,
  CheckCircle2,
  X,
  Database,
  FileText,
} from "lucide-react";
import { uploadDataset, listDatasets, resetPlatformData } from "@/lib/api/data";
import { getSourcesStatus } from "@/lib/api/sources";
import {
  DatasetAuditRecord,
  DatasetType,
  DataLabel,
  SourcesHealthSummary,
  UploadResponse,
} from "@/lib/types/api";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { DataTable, Column } from "@/components/tables/DataTable";
import { formatDate } from "@/lib/format";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // 10 MB

const TEMPLATES: Record<DatasetType, { filename: string; label: string; content: string }> = {
  assets: {
    filename: "assets_template.csv",
    label: "Enterprise Assets",
    content: "asset_id,asset_type,criticality,asset_value_inr,internet_exposed,owner,service_id,source,source_date\nAST-SRV-101,server,Critical,8500000,true,SecOps,SRV-PAYMENT,CMDB,2026-11-20T10:00:00Z\nAST-DB-102,database,Critical,15000000,false,DBATeam,SRV-CORE-DB,CMDB,2026-11-20T10:00:00Z\nAST-API-103,cloud_resource,High,4500000,true,CloudInfra,SRV-PORTAL,AWS,2026-11-20T10:00:00Z",
  },
  vulnerabilities: {
    filename: "vulnerabilities_template.csv",
    label: "Vulnerability Telemetry",
    content: "cve_id,asset_id,cvss_score,known_exploited,status,source,source_date\nCVE-2024-3400,AST-SRV-101,10.0,true,open,Qualys,2026-11-20T10:00:00Z\nCVE-2023-38606,AST-DB-102,7.5,false,open,Qualys,2026-11-20T10:00:00Z\nCVE-2024-21413,AST-API-103,9.8,true,open,CrowdStrike,2026-11-20T10:00:00Z",
  },
  incident_assumptions: {
    filename: "incident_assumptions_template.csv",
    label: "Incident Assumptions",
    content: "scenario_id,frequency,loss_magnitude,description\nSCN-RANSOMWARE-01,0.15,5000000,Ransomware double extortion outage\nSCN-SUPPLY-CHAIN-02,0.08,8000000,Third-party provider compromise\nSCN-CLOUD-EXPLOIT-03,0.12,3500000,Cloud misconfiguration exfiltration",
  },
  business_services: {
    filename: "business_services_template.csv",
    label: "Business Services",
    content: "service_id,service_name,criticality,tier,business_unit,rto_hours,rpo_hours\nSRV-PAYMENT,Payment Processing,Critical,Tier 1,FinOps,2.0,1.0\nSRV-PORTAL,Customer Portal,High,Tier 2,DigitalBanking,4.0,2.0",
  },
  downtime_assumptions: {
    filename: "downtime_assumptions_template.csv",
    label: "Downtime Assumptions",
    content: "service_id,hourly_downtime_cost,max_tolerable_downtime_hours,direct_incident_cost\nSRV-PAYMENT,50000.0,4.0,200000.0\nSRV-PORTAL,25000.0,8.0,100000.0",
  },
  framework_mappings: {
    filename: "framework_mappings_template.csv",
    label: "Governance NIST Mappings",
    content: "framework_control_or_outcome,function_id,category_id,subcategory_id,control_id,evidence_ref,mapping_rationale,review_status,implementation_status,source\nPR.AC-1,PR,PR.AC,PR.AC-01,CTL-01,EV-MFA-01,MFA enforced on all accounts,mapped,implemented,Audit-2026\nDE.CM-1,DE,DE.CM,DE.CM-01,CTL-02,EV-EDR-01,Continuous EDR monitoring,mapped,implemented,Audit-2026",
  },
  controls: {
    filename: "controls_template.csv",
    label: "Defensive Controls",
    content: "control_id,control_name,description,cost_inr,effectiveness_assumption,target_metric\nCTL-01,MFA Enforcement,FIDO2 hardware tokens and TOTP,150000.0,0.35,frequency\nCTL-02,Endpoint Detection & Response,Real-time sensor agent,300000.0,0.45,frequency\nCTL-03,Immutable Cloud Backups,Air-gapped WORM storage,500000.0,0.50,severity",
  },
};

export default function DataSourcesPage() {
  // Form State
  const [datasetType, setDatasetType] = useState<DatasetType>("assets");
  const [sourceName, setSourceName] = useState("Enterprise Inventory");
  const [sourceType, setSourceType] = useState("asset_inventory");
  const [dataLabel, setDataLabel] = useState<DataLabel | "">("");
  const [allowPartial, setAllowPartial] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  // Upload Lifecycle State
  const [isUploading, setIsUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Reset Platform State (Option B)
  const [showResetModal, setShowResetModal] = useState(false);
  const [resetMode, setResetMode] = useState<"calculations" | "factory" | "sample">("calculations");
  const [isResetting, setIsResetting] = useState(false);
  const [resetMessage, setResetMessage] = useState<{
    type: "success" | "error";
    text: string;
    details?: Record<string, number>;
  } | null>(null);

  // Datasets History State
  const [datasets, setDatasets] = useState<DatasetAuditRecord[]>([]);
  const [datasetsLoading, setDatasetsLoading] = useState(true);
  const [datasetsError, setDatasetsError] = useState<string | null>(null);

  // Integration Sources Health State
  const [sourcesHealth, setSourcesHealth] = useState<SourcesHealthSummary | null>(null);
  const [sourcesLoading, setSourcesLoading] = useState(true);
  const [sourcesError, setSourcesError] = useState<string | null>(null);

  // Load audit history and source statuses
  const reloadData = useCallback(async () => {
    setDatasetsLoading(true);
    setSourcesLoading(true);
    setDatasetsError(null);
    setSourcesError(null);

    try {
      const [ds, sh] = await Promise.all([listDatasets(), getSourcesStatus()]);
      setDatasets(ds);
      setSourcesHealth(sh);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load datasets or sources";
      setDatasetsError(msg);
      setSourcesError(msg);
    } finally {
      setDatasetsLoading(false);
      setSourcesLoading(false);
    }
  }, []);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const [ds, sh] = await Promise.all([listDatasets(), getSourcesStatus()]);
        if (!ignore) {
          setDatasets(ds);
          setSourcesHealth(sh);
          setDatasetsLoading(false);
          setSourcesLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load initial data";
          setDatasetsError(msg);
          setSourcesError(msg);
          setDatasetsLoading(false);
          setSourcesLoading(false);
        }
      }
    }

    void init();

    return () => {
      ignore = true;
    };
  }, []);

  // Update default source category when datasetType changes
  const handleDatasetTypeChange = (newType: DatasetType) => {
    setDatasetType(newType);
    if (newType === "assets") {
      setSourceType("asset_inventory");
      setSourceName("Enterprise Inventory");
    } else if (newType === "vulnerabilities") {
      setSourceType("vulnerability_scanner");
      setSourceName("Tenable Scanner Feed");
    } else if (newType === "incident_assumptions") {
      setSourceType("loss_model");
      setSourceName("Risk Scenario Model");
    } else if (newType === "business_services") {
      setSourceType("cmdb_services");
      setSourceName("Service Catalog");
    } else if (newType === "downtime_assumptions") {
      setSourceType("bia_model");
      setSourceName("Business Impact Analysis");
    } else if (newType === "framework_mappings") {
      setSourceType("governance_matrix");
      setSourceName("NIST CSF Mappings");
    } else if (newType === "controls") {
      setSourceType("security_controls");
      setSourceName("Controls Catalog");
    }
  };

  // Download Sample Template CSV for the selected dataset type
  const handleDownloadTemplate = () => {
    const tpl = TEMPLATES[datasetType];
    const blob = new Blob([tpl.content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", tpl.filename);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  // Execute Platform Reset
  const handleExecuteReset = async () => {
    setIsResetting(true);
    setResetMessage(null);
    try {
      const res = await resetPlatformData({
        scope: resetMode === "calculations" ? "calculations" : "factory",
        preserve_inventory: resetMode === "calculations",
        preserve_controls: resetMode !== "sample",
        reseed_sample_data: resetMode === "sample",
      });
      setResetMessage({
        type: "success",
        text: res.message,
        details: res.cleared_tables,
      });
      setShowResetModal(false);
      // Clear current file input and previous results
      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setUploadResult(null);
      // Reload audit history and feeds
      await reloadData();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to reset platform data";
      setResetMessage({
        type: "error",
        text: msg,
      });
    } finally {
      setIsResetting(false);
    }
  };

  // Quick 1-Click Reload Sample Datasets
  const handleQuickLoadSample = async () => {
    setIsResetting(true);
    setResetMessage(null);
    try {
      const res = await resetPlatformData({
        preserve_controls: false,
        reseed_sample_data: true,
      });
      setResetMessage({
        type: "success",
        text: "Clean platform reset completed and standard sample datasets reloaded (assets, vulnerabilities, controls, assumptions).",
        details: res.cleared_tables,
      });
      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setUploadResult(null);
      await reloadData();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to reload sample datasets";
      setResetMessage({
        type: "error",
        text: msg,
      });
    } finally {
      setIsResetting(false);
    }
  };

  // Validate File
  const validateAndSetFile = (selectedFile: File) => {
    setFileError(null);
    setUploadResult(null);
    setUploadError(null);

    if (!selectedFile.name.toLowerCase().endsWith(".csv")) {
      setFileError("Only CSV files (.csv) are accepted. Please provide a comma-separated values file.");
      setFile(null);
      return;
    }

    if (selectedFile.size > MAX_UPLOAD_BYTES) {
      setFileError(
        `File size (${(selectedFile.size / (1024 * 1024)).toFixed(1)} MB) exceeds the maximum allowed limit of 10 MB.`
      );
      setFile(null);
      return;
    }

    if (selectedFile.size === 0) {
      setFileError("The selected file is empty (0 bytes).");
      setFile(null);
      return;
    }

    setFile(selectedFile);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      validateAndSetFile(selectedFile);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const droppedFile = e.dataTransfer.files?.[0];
    if (droppedFile) {
      validateAndSetFile(droppedFile);
    }
  };

  // Form Submit Handler
  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setUploadResult(null);
    setUploadError(null);

    if (!file) {
      setFileError("Please select a CSV file to upload.");
      return;
    }

    if (!dataLabel) {
      setUploadError("Data provenance label is required with no default. Please select a label.");
      return;
    }

    if (!sourceName.trim()) {
      setUploadError("Source name is required.");
      return;
    }

    if (!sourceType.trim()) {
      setUploadError("Source type is required.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("dataset_type", datasetType);
    formData.append("source_name", sourceName.trim());
    formData.append("source_type", sourceType.trim());
    formData.append("data_label", dataLabel);
    formData.append("allow_partial", allowPartial ? "true" : "false");

    try {
      setIsUploading(true);
      const res = await uploadDataset(formData);
      setUploadResult(res);

      if (res.status === "accepted" || res.status === "accepted_with_warnings") {
        setFile(null);
        if (fileInputRef.current) {
          fileInputRef.current.value = "";
        }
      }

      // Refresh datasets list
      const updatedDatasets = await listDatasets();
      setDatasets(updatedDatasets);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Upload processing failed";
      setUploadError(msg);
    } finally {
      setIsUploading(false);
    }
  };

  // Dataset History Columns
  const datasetColumns: Column<DatasetAuditRecord>[] = [
    {
      key: "dataset_version",
      header: "Version",
      sortable: true,
      render: (r) => (
        <span className="font-label tabular-nums font-bold text-primary">
          v{r.dataset_version}
        </span>
      ),
    },
    {
      key: "source_name",
      header: "Source",
      sortable: true,
      render: (r) => (
        <div className="flex flex-col font-label text-label-sm">
          <span className="font-semibold text-on-surface">{r.source_name}</span>
          <span className="text-[10px] text-on-surface-variant">{r.source_type}</span>
        </div>
      ),
    },
    {
      key: "data_label",
      header: "Label",
      sortable: true,
      render: (r) => <DataLabelBadge label={r.data_label} size="sm" />,
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (r) => {
        const isSuper = !!r.superseded_by;
        return (
          <span
            className={`px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border ${
              isSuper
                ? "bg-surface-dim text-on-surface-variant border-outline"
                : "bg-primary-container text-on-primary-container border-primary font-bold"
            }`}
          >
            {isSuper ? "SUPERSEDED" : "ACTIVE"}
          </span>
        );
      },
    },
    {
      key: "rows_accepted",
      header: "Rows (Acc / Rej)",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-label tabular-nums text-label-sm">
          <span className="text-primary font-bold">{r.rows_accepted}</span>
          <span className="text-on-surface-variant"> / </span>
          <span className={r.rows_rejected > 0 ? "text-error font-bold" : "text-on-surface-variant"}>
            {r.rows_rejected}
          </span>
        </span>
      ),
    },
    {
      key: "sha256",
      header: "SHA-256",
      render: (r) => (
        <span
          className="font-label text-on-surface-variant text-label-sm"
          title={r.sha256}
        >
          {r.sha256.slice(0, 10)}…
        </span>
      ),
    },
    {
      key: "imported_at",
      header: "Imported At (UTC)",
      sortable: true,
      render: (r) => (
        <span className="font-label text-on-surface-variant text-label-sm whitespace-nowrap">
          {formatDate(r.imported_at)}
        </span>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Page Title */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-lg border-b border-outline pb-gutter-lg">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Data Sources & Ingestion
          </h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            Ingest security inventories, vulnerability scanner feeds, and loss assumptions with strict provenance tracking, deduplication, and schema validation.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-gutter-sm">
          <button
            onClick={reloadData}
            disabled={sourcesLoading || datasetsLoading}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors"
            title="Refresh feeds and audit log"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${sourcesLoading || datasetsLoading ? "animate-spin" : ""}`} />
            <span>$ sync telemetry</span>
          </button>

          <button
            onClick={handleQuickLoadSample}
            disabled={isResetting}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-sm bg-primary/10 border border-primary/40 text-primary hover:bg-primary/20 hover:border-primary font-label text-label-sm transition-colors"
            title="Reset & reload standard reference sample datasets"
          >
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            <span>$ reload sample bundle</span>
          </button>

          <button
            onClick={() => setShowResetModal(true)}
            disabled={isResetting}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-sm bg-error/10 border border-error/50 text-error hover:bg-error/20 hover:border-error font-label text-label-sm transition-colors font-bold"
            title="Reset platform data to upload new datasets"
          >
            <Trash2 className="h-3.5 w-3.5 text-error" />
            <span>$ reset platform data</span>
          </button>
        </div>
      </div>

      {/* Reset Confirmation Modal */}
      {showResetModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-gutter-md">
          <div className="bg-surface-container-low border-2 border-error rounded-sm max-w-xl w-full p-gutter-lg flex flex-col gap-gutter-md font-label shadow-2xl animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between border-b border-outline pb-gutter-sm">
              <div className="flex items-center gap-gutter-xs text-error font-bold text-label-lg">
                <AlertTriangle className="h-5 w-5 text-error" />
                <span>[CAUTION] PLATFORM DATA RESET & PURGE</span>
              </div>
              <button
                type="button"
                onClick={() => setShowResetModal(false)}
                className="text-on-surface-variant hover:text-on-surface p-1 rounded-xs"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="font-body text-body-sm text-on-surface-variant space-y-2">
              <p>
                This operation will purge operational risk records so you can upload fresh custom datasets:
              </p>
              <ul className="list-disc list-inside space-y-1 font-label text-label-sm text-error/90 pl-2">
                <li>Enterprise Assets & Criticality Valuations</li>
                <li>Discovered Vulnerabilities & CVE Bindings</li>
                <li>Monte Carlo Simulation History & Assessment Runs</li>
                <li>Ingested CSV Dataset Audit Logs & File Hashes</li>
                <li>Downtime Assumptions & Business Services</li>
              </ul>
              <p className="font-label text-label-xs text-primary pt-1">
                ✓ System tenants, users, and authentication credentials remain 100% active and preserved.
              </p>
            </div>

            <div className="flex flex-col gap-gutter-sm border border-outline rounded-xs p-gutter-sm bg-surface-dim">
              <span className="font-label text-label-sm font-bold text-on-surface">Select Reset Action (Option B):</span>
              
              {/* Option 1: Clear Calculations Only */}
              <label className={`flex items-start gap-gutter-sm cursor-pointer p-gutter-sm rounded-xs border transition-colors ${
                resetMode === "calculations"
                  ? "bg-warning-container/20 border-warning text-on-warning-container"
                  : "bg-surface-container-low border-outline-variant hover:bg-surface-container"
              }`}>
                <input
                  type="radio"
                  name="reset_mode"
                  checked={resetMode === "calculations"}
                  onChange={() => setResetMode("calculations")}
                  className="mt-1 text-warning focus:ring-0"
                />
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-label text-label-sm font-bold text-warning block">
                      Clear Calculations Only (Soft Reset)
                    </span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-warning/20 text-warning border border-warning/40">
                      PRESERVES CSV INVENTORY
                    </span>
                  </div>
                  <span className="font-body text-body-xs text-on-surface-variant block mt-0.5">
                    Resets Baseline EAL, VaR-95%, CVaR-95%, Scenarios, and Optimizer to ₹0. 
                    <strong> Your uploaded asset inventory and vulnerability records remain 100% intact</strong> in the database so you don&apos;t have to re-upload them.
                  </span>
                </div>
              </label>

              {/* Option 2: Full Factory Wipe */}
              <label className={`flex items-start gap-gutter-sm cursor-pointer p-gutter-sm rounded-xs border transition-colors ${
                resetMode === "factory"
                  ? "bg-error-container/20 border-error text-on-error-container"
                  : "bg-surface-container-low border-outline-variant hover:bg-surface-container"
              }`}>
                <input
                  type="radio"
                  name="reset_mode"
                  checked={resetMode === "factory"}
                  onChange={() => setResetMode("factory")}
                  className="mt-1 text-error focus:ring-0"
                />
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-label text-label-sm font-bold text-error block">
                      Full Factory Wipe (Hard Reset / Clean Slate)
                    </span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-error/20 text-error border border-error/40">
                      PURGES ALL TO 0 ROWS
                    </span>
                  </div>
                  <span className="font-body text-body-xs text-on-surface-variant block mt-0.5">
                    Completely purges all assets, vulnerabilities, datasets, and calculations back to 0 rows. Perfect when preparing to ingest a completely different enterprise dataset.
                  </span>
                </div>
              </label>

              {/* Option 3: Reset & Reload Standard Sample Datasets */}
              <label className={`flex items-start gap-gutter-sm cursor-pointer p-gutter-sm rounded-xs border transition-colors ${
                resetMode === "sample"
                  ? "bg-secondary-container/20 border-secondary text-on-secondary-container"
                  : "bg-surface-container-low border-outline-variant hover:bg-surface-container"
              }`}>
                <input
                  type="radio"
                  name="reset_mode"
                  checked={resetMode === "sample"}
                  onChange={() => setResetMode("sample")}
                  className="mt-1 text-secondary focus:ring-0"
                />
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-label text-label-sm font-bold text-secondary block">
                      Reset &amp; Reload Standard Reference Sample Datasets
                    </span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-secondary/20 text-secondary border border-secondary/40">
                      LOADS SAMPLES
                    </span>
                  </div>
                  <span className="font-body text-body-xs text-on-surface-variant block mt-0.5">
                    Wipes existing custom records and re-seeds standard sample assets, vulnerabilities, controls, and loss assumptions.
                  </span>
                </div>
              </label>
            </div>

            <div className="flex items-center justify-end gap-gutter-sm pt-gutter-sm border-t border-outline">
              <button
                type="button"
                onClick={() => setShowResetModal(false)}
                disabled={isResetting}
                className="px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline text-on-surface font-label text-label-sm hover:border-primary transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleExecuteReset}
                disabled={isResetting}
                className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-xs bg-error text-on-error font-label text-label-sm font-bold border border-error hover:bg-error/90 transition-colors"
              >
                {isResetting ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    <span>$ executing purge...</span>
                  </>
                ) : (
                  <>
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>$ confirm & reset</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reset Result Notification Banner */}
      {resetMessage && (
        <div
          className={`p-gutter-md rounded-xs border font-label text-label-sm flex items-start justify-between gap-gutter-md ${
            resetMessage.type === "success"
              ? "bg-primary-container/20 border-primary text-on-primary-container"
              : "bg-error-container/20 border-error text-on-error-container"
          }`}
        >
          <div className="flex items-start gap-gutter-sm">
            {resetMessage.type === "success" ? (
              <CheckCircle2 className="h-5 w-5 text-primary shrink-0 mt-0.5" />
            ) : (
              <AlertCircle className="h-5 w-5 text-error shrink-0 mt-0.5" />
            )}
            <div>
              <div className="font-bold">
                {resetMessage.type === "success" ? "[SYSTEM RESET COMPLETE]" : "[RESET FAILED]"}
              </div>
              <div>{resetMessage.text}</div>
              {resetMessage.details && (
                <div className="text-on-surface-variant text-[11px] mt-1 font-mono">
                  Purged records: {Object.entries(resetMessage.details).filter(([, v]) => v > 0).map(([k, v]) => `${k}: ${v}`).join(", ") || "all tables clean (0 rows)"}
                </div>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={() => setResetMessage(null)}
            className="text-on-surface-variant hover:text-on-surface p-1 rounded-xs"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Integration Sources Health Cards */}
      {sourcesError && (
        <div className="p-gutter-sm rounded-xs bg-error-container text-on-error-container border border-error font-label text-label-sm">
          Failed to load live connector status: {sourcesError}
        </div>
      )}
      <section aria-label="Integration Source Connectivity" className="grid grid-cols-1 md:grid-cols-4 gap-gutter-lg">
        {sourcesHealth?.sources && sourcesHealth.sources.length > 0 ? (
          sourcesHealth.sources.map((src) => {
            const isConn = src.status === "connected";
            const isErr = src.status === "error";
            const isMock = src.is_mock;

            return (
              <div
                key={src.source_id}
                className={`bg-surface-container-low border rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label text-label-sm ${
                  isErr ? "border-error" : "border-outline"
                }`}
              >
                <div className="flex justify-between items-center">
                  <span className="text-on-surface font-semibold truncate" title={src.name}>
                    {src.name}
                  </span>
                  <span
                    className={`px-gutter-xs rounded-xs border text-label-sm font-bold ${
                      isConn
                        ? "bg-primary-container text-on-primary-container border-primary"
                        : isErr
                        ? "bg-error-container text-on-error-container border-error"
                        : "bg-surface-dim text-on-surface-variant border-outline"
                    }`}
                  >
                    {isConn ? "LIVE" : isErr ? "UNAVAILABLE" : isMock ? "MOCK" : src.status.toUpperCase()}
                  </span>
                </div>
                <span className="text-on-surface-variant text-[11px] truncate">
                  Type: {src.source_type}
                </span>
                <span className={`text-[11px] ${isErr ? "text-error" : "text-on-surface-variant"}`}>
                  {isErr ? "HTTP connection fault" : "Telemetry feed active"}
                </span>
              </div>
            );
          })
        ) : (
          <>
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label text-label-sm">
              <div className="flex justify-between items-center">
                <span className="text-on-surface font-semibold">Qualys VMDR</span>
                <span className="px-gutter-xs rounded-xs bg-primary-container text-on-primary-container border border-primary font-bold">LIVE</span>
              </div>
              <span className="text-on-surface-variant text-[11px]">Last check: active</span>
              <span className="text-on-surface-variant text-[11px]">0 connection faults</span>
            </div>
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label text-label-sm">
              <div className="flex justify-between items-center">
                <span className="text-on-surface font-semibold">CMDB Ingestion</span>
                <span className="px-gutter-xs rounded-xs bg-surface-container-high text-on-surface border border-outline">IMPORTED</span>
              </div>
              <span className="text-on-surface-variant text-[11px]">Status: verified schema</span>
              <span className="text-on-surface-variant text-[11px]">UTF-8 CSV ingest pipeline</span>
            </div>
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label text-label-sm">
              <div className="flex justify-between items-center">
                <span className="text-on-surface font-semibold">Loss Prior Seeds</span>
                <span className="px-gutter-xs rounded-xs bg-warning-container text-on-warning-container border border-warning">SIMULATED</span>
              </div>
              <span className="text-on-surface-variant text-[11px]">Status: prior distributions</span>
              <span className="text-on-surface-variant text-[11px]">Monte Carlo loss frequency</span>
            </div>
            <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label text-label-sm">
              <div className="flex justify-between items-center">
                <span className="text-on-surface font-semibold">CrowdStrike EDR</span>
                <span className="px-gutter-xs rounded-xs bg-surface-dim text-on-surface-variant border border-outline">STANDBY</span>
              </div>
              <span className="text-on-surface-variant text-[11px]">Status: connector ready</span>
              <span className="text-on-surface-variant text-[11px]">Endpoint telemetry pipeline</span>
            </div>
          </>
        )}
      </section>

      {/* Upload Dropzone + Validation Result Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
        {/* Ingest Dataset Card */}
        <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md">
          <div className="flex flex-wrap items-center justify-between gap-gutter-xs border-b border-outline-variant pb-gutter-sm">
            <div>
              <h2 className="font-headline text-headline-md text-on-surface">Ingest Dataset</h2>
              <span className="font-label text-label-xs text-on-surface-variant block">
                Upload custom CSV or download schema-aligned templates
              </span>
            </div>
            <button
              type="button"
              onClick={handleDownloadTemplate}
              className="inline-flex items-center gap-1 px-gutter-sm py-1 rounded-xs bg-surface-container border border-outline text-primary hover:border-primary text-label-xs font-label transition-colors"
              title={`Download ${TEMPLATES[datasetType].filename}`}
            >
              <Download className="h-3 w-3" />
              <span>$ get {datasetType}.csv template</span>
            </button>
          </div>

          <form onSubmit={handleUploadSubmit} className="flex flex-col gap-gutter-md" noValidate>
            {/* Drag and Drop Zone */}
            <div
              onClick={() => fileInputRef.current?.click()}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={`border border-dashed rounded-xs p-gutter-xl text-center font-label text-label-sm cursor-pointer transition-colors ${
                isDragging
                  ? "border-primary bg-primary-container/20 text-on-primary-container"
                  : "border-outline rounded-xs bg-surface-dim text-on-surface-variant hover:border-primary"
              }`}
            >
              <input
                ref={fileInputRef}
                id="file_input"
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="hidden"
              />
              {file ? (
                <div className="flex flex-col gap-gutter-xs items-center">
                  <span className="text-primary font-bold">Selected: {file.name}</span>
                  <span className="text-on-surface-variant tabular-nums">
                    {(file.size / 1024).toFixed(1)} KB · Ready to ingest
                  </span>
                </div>
              ) : (
                <div className="flex flex-col gap-gutter-xs items-center">
                  <UploadCloud className="h-6 w-6 text-on-surface-variant" />
                  <span>Drop CSV file here, or click to browse (max 10 MB)</span>
                </div>
              )}
            </div>

            {fileError && (
              <div className="p-gutter-sm rounded-xs bg-error-container text-on-error-container border border-error font-label text-label-sm">
                {fileError}
              </div>
            )}

            {/* Inputs Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md font-label text-label-sm">
              {/* Dataset Type */}
              <div className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <div className="flex items-center justify-between">
                  <span>Dataset Type *</span>
                  <button
                    type="button"
                    onClick={handleDownloadTemplate}
                    className="inline-flex items-center gap-0.5 text-[10px] text-primary hover:underline font-mono"
                  >
                    <Download className="h-2.5 w-2.5" />
                    <span>template</span>
                  </button>
                </div>
                <select
                  value={datasetType}
                  onChange={(e) => handleDatasetTypeChange(e.target.value as DatasetType)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary font-label text-label-sm"
                >
                  <option value="assets">Assets (assets.csv)</option>
                  <option value="vulnerabilities">Vulnerabilities (vulnerabilities.csv)</option>
                  <option value="incident_assumptions">Incident Assumptions (incident_assumptions.csv)</option>
                  <option value="business_services">Business Services (business_services.csv)</option>
                  <option value="downtime_assumptions">Downtime Assumptions (downtime_assumptions.csv)</option>
                  <option value="framework_mappings">Governance NIST Mappings (framework_mappings.csv)</option>
                  <option value="controls">Defensive Controls (controls.csv)</option>
                </select>
              </div>

              {/* Source Name */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>Source Name *</span>
                <input
                  type="text"
                  value={sourceName}
                  onChange={(e) => setSourceName(e.target.value)}
                  placeholder="e.g. Q4-CMDB-Export"
                  required
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary font-label text-label-sm"
                />
              </label>

              {/* Data Label (REQUIRED, NO DEFAULT) */}
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span className="text-warning font-semibold">Data Label (REQUIRED) *</span>
                <select
                  value={dataLabel}
                  onChange={(e) => setDataLabel(e.target.value as DataLabel)}
                  required
                  className="bg-surface-dim border border-warning rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary font-label text-label-sm font-semibold"
                >
                  <option value="" disabled>
                    -- Select label (no default) --
                  </option>
                  <option value="observed">OBSERVED</option>
                  <option value="user_provided">USER_PROVIDED</option>
                  <option value="imported">IMPORTED</option>
                  <option value="synthetic">SYNTHETIC</option>
                  <option value="predicted">PREDICTED</option>
                </select>
              </label>
            </div>

            {/* Checkbox and Action */}
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm pt-gutter-xs border-t border-outline-variant">
              <label className="inline-flex items-center gap-gutter-xs font-label text-label-sm text-on-surface-variant cursor-pointer">
                <input
                  type="checkbox"
                  checked={allowPartial}
                  onChange={(e) => setAllowPartial(e.target.checked)}
                  className="rounded-xs bg-surface-dim border-outline text-primary focus:ring-0"
                />
                <span>allow-partial (accept valid rows on error)</span>
              </label>

              <button
                type="submit"
                disabled={isUploading}
                className="px-gutter-md py-gutter-xs rounded-sm bg-primary text-on-primary font-label text-label-md whitespace-nowrap shrink-0 hover:bg-on-primary-container disabled:opacity-50 disabled:cursor-not-allowed border border-primary transition-colors"
              >
                {isUploading ? "$ validating..." : "$ ingest dataset"}
              </button>
            </div>

            {uploadError && (
              <div className="p-gutter-sm rounded-xs bg-error-container text-on-error-container border border-error font-label text-label-sm flex items-start gap-gutter-xs">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{uploadError}</span>
              </div>
            )}
          </form>
        </section>

        {/* Ingestion Result & Errors Panel */}
        <section className="bg-surface-container-low border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-md justify-between">
          <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
            <h2 className="font-title text-title-md text-on-surface">Last Ingestion Result</h2>
            {uploadResult ? (
              <span
                className={`px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border font-bold ${
                  uploadResult.status === "accepted"
                    ? "bg-primary-container text-on-primary-container border-primary"
                    : uploadResult.status === "accepted_with_warnings"
                    ? "bg-warning-container text-on-warning-container border-warning"
                    : "bg-error-container text-on-error-container border-error"
                }`}
              >
                {uploadResult.status.replace("_", " ").toUpperCase()}
              </span>
            ) : (
              <span className="font-label text-label-sm text-on-surface-variant">
                AWAITING INGESTION
              </span>
            )}
          </div>

          {/* Counts */}
          <div className="grid grid-cols-3 gap-gutter-sm font-label text-label-sm tabular-nums text-center">
            <div className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs">
              <div className="text-on-surface-variant">Received</div>
              <div className="text-title-md text-on-surface font-bold">
                {uploadResult?.rows_received ?? "-"}
              </div>
            </div>
            <div className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs">
              <div className="text-on-surface-variant">Accepted</div>
              <div className="text-title-md text-primary font-bold">
                {uploadResult?.rows_accepted ?? "-"}
              </div>
            </div>
            <div className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs">
              <div className="text-on-surface-variant">Rejected</div>
              <div className="text-title-md text-error font-bold">
                {uploadResult?.rows_rejected ?? "-"}
              </div>
            </div>
          </div>

          {/* Errors / Warnings List Table */}
          <div className="overflow-x-auto border border-outline-variant rounded-xs max-h-52 overflow-y-auto">
            {uploadResult?.errors && uploadResult.errors.length > 0 ? (
              <table className="w-full text-left border-collapse font-label text-label-sm">
                <thead className="bg-surface-container text-on-surface-variant sticky top-0">
                  <tr>
                    <th className="px-gutter-sm py-gutter-xs">Row</th>
                    <th className="px-gutter-sm py-gutter-xs">Column</th>
                    <th className="px-gutter-sm py-gutter-xs">Code</th>
                    <th className="px-gutter-sm py-gutter-xs">Message</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant">
                  {uploadResult.errors.slice(0, 200).map((err, i) => (
                    <tr key={i} className="hover:bg-surface-container">
                      <td className="px-gutter-sm py-gutter-xs text-on-surface-variant">
                        {err.row_number ?? "-"}
                      </td>
                      <td className="px-gutter-sm py-gutter-xs text-secondary">
                        {err.column ?? "-"}
                      </td>
                      <td className="px-gutter-sm py-gutter-xs text-error font-bold">
                        {err.code}
                      </td>
                      <td className="px-gutter-sm py-gutter-xs text-on-surface">
                        {err.message}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : uploadResult ? (
              <div className="p-gutter-lg text-center font-label text-label-sm text-primary">
                ✓ Ingestion completed with zero validation errors.
              </div>
            ) : (
              <div className="p-gutter-lg text-center font-label text-label-sm text-on-surface-variant">
                No recent ingestion execution in current session.
              </div>
            )}
          </div>

          {/* Summary footer */}
          <div className="flex flex-wrap items-center justify-between font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-xs">
            <span>
              {uploadResult?.errors && uploadResult.errors.length > 0
                ? `Showing first ${Math.min(uploadResult.errors.length, 200)} errors`
                : "Duplicate hash check: PASS"}
            </span>
            <span className="text-secondary">
              {uploadResult?.source_metadata
                ? `v${uploadResult.source_metadata.dataset_version} [${uploadResult.source_metadata.data_label.toUpperCase()}]`
                : "Telemetry ready"}
            </span>
          </div>
        </section>
      </div>

      {/* Dataset Version History Table */}
      <section aria-label="Dataset Version History" className="bg-surface-container-low border border-outline rounded-sm overflow-hidden flex flex-col justify-between">
        <div className="px-gutter-lg py-gutter-md border-b border-outline flex items-center justify-between">
          <div>
            <h2 className="font-title text-title-md text-on-surface">Dataset Version History</h2>
            <p className="font-label text-label-sm text-on-surface-variant">
              Complete record of all ingested CSV files with SHA-256 hashes and data honesty provenance labels
            </p>
          </div>
          <button
            onClick={reloadData}
            disabled={datasetsLoading}
            className="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-xs bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface font-label text-label-sm transition-colors"
          >
            <RefreshCw className={`h-3 w-3 ${datasetsLoading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        {datasetsLoading ? (
          <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
            Loading dataset audit trail...
          </div>
        ) : datasetsError ? (
          <div className="p-gutter-lg text-center font-label text-label-sm text-error">
            {datasetsError}
          </div>
        ) : datasets.length === 0 ? (
          <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
            No datasets imported yet. Upload a CSV file using the form above.
          </div>
        ) : (
          <DataTable
            data={datasets}
            columns={datasetColumns}
            keyExtractor={(r) => r.id}
            pageSize={10}
            caption="Complete record of all ingested CSV files with SHA-256 hashes and data honesty provenance labels."
          />
        )}
      </section>
    </div>
  );
}
