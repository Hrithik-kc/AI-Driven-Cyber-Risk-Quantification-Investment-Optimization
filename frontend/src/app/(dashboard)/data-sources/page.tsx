"use client";

import React, { useEffect, useState, useRef, useCallback } from "react";
import {
  UploadCloud,
  AlertCircle,
  Clock,
  History,
  CheckCircle2,
  FileWarning,
  RefreshCw,
  Server,
} from "lucide-react";
import { uploadDataset, listDatasets } from "@/lib/api/data";
import { getSourcesStatus } from "@/lib/api/sources";
import {
  DatasetAuditRecord,
  DatasetType,
  DataLabel,
  SourcesHealthSummary,
  UploadResponse,
} from "@/lib/types/api";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { DataTable, Column } from "@/components/tables/DataTable";
import { formatDate } from "@/lib/format";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // 10 MB

export default function DataSourcesPage() {
  // Form State
  const [datasetType, setDatasetType] = useState<DatasetType>("assets");
  const [sourceName, setSourceName] = useState("Enterprise Inventory");
  const [sourceType, setSourceType] = useState("asset_inventory");
  const [dataLabel, setDataLabel] = useState<DataLabel | "">("");
  const [allowPartial, setAllowPartial] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  // Upload Lifecycle State
  const [isUploading, setIsUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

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

  // File Picker Validation
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    setUploadResult(null);
    setUploadError(null);

    const selectedFile = e.target.files?.[0];
    if (!selectedFile) {
      setFile(null);
      return;
    }

    // Check extension
    if (!selectedFile.name.toLowerCase().endsWith(".csv")) {
      setFileError("Only CSV files (.csv) are accepted. Please provide a comma-separated values file.");
      setFile(null);
      return;
    }

    // Check size limit (10MB)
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
      setUploadError("Data label is required with no default. Please select observed, user_provided, synthetic, or predicted.");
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

      // Reset file input if accepted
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
      key: "id",
      header: "ID",
      width: "60px",
      sortable: true,
      render: (r) => <span className="font-mono text-slate-500">#{r.id}</span>,
    },
    {
      key: "dataset_type",
      header: "Dataset Type",
      sortable: true,
      render: (r) => (
        <span className="font-semibold text-slate-800 dark:text-slate-200">
          {r.dataset_type}
        </span>
      ),
    },
    {
      key: "dataset_version",
      header: "Version",
      sortable: true,
      render: (r) => (
        <span className="inline-flex items-center gap-1">
          <span className="font-mono">v{r.dataset_version}</span>
          {r.superseded_by && (
            <span className="rounded bg-slate-100 text-slate-600 dark:bg-slate-800 text-[10px] px-1 py-0.5">
              Superseded
            </span>
          )}
        </span>
      ),
    },
    {
      key: "sha256",
      header: "SHA-256",
      render: (r) => (
        <span
          className="font-mono text-slate-500 text-[11px]"
          title={r.sha256}
        >
          {r.sha256.slice(0, 12)}…
        </span>
      ),
    },
    {
      key: "source_name",
      header: "Source",
      sortable: true,
      render: (r) => (
        <div className="flex flex-col">
          <span className="font-medium text-slate-700 dark:text-slate-300">
            {r.source_name}
          </span>
          <span className="text-[10px] text-slate-400">{r.source_type}</span>
        </div>
      ),
    },
    {
      key: "data_label",
      header: "Provenance Label",
      sortable: true,
      render: (r) => <DataLabelBadge label={r.data_label} size="sm" />,
    },
    {
      key: "rows_accepted",
      header: "Rows (Acc/Rej)",
      sortable: true,
      align: "right",
      render: (r) => (
        <span className="font-mono">
          <span className="text-emerald-600 font-semibold">{r.rows_accepted}</span>
          <span className="text-slate-400"> / </span>
          <span className={r.rows_rejected > 0 ? "text-rose-600 font-semibold" : "text-slate-400"}>
            {r.rows_rejected}
          </span>
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (r) => {
        const isOk = r.status === "accepted" || r.status === "accepted_with_warnings";
        return (
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium ${
              isOk
                ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
            }`}
          >
            {r.status}
          </span>
        );
      },
    },
    {
      key: "imported_at",
      header: "Imported At (UTC)",
      sortable: true,
      render: (r) => (
        <span className="text-slate-500 whitespace-nowrap text-[11px]">
          {formatDate(r.imported_at)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
          Data Sources & Ingestion
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Upload security inventories, vulnerability scanner feeds, and loss assumptions with strict provenance tracking, deduplication, and schema validation.
        </p>
      </div>

      {/* Grid: Upload Form + Source Connectivity */}
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
        {/* Upload Form (2 cols) */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-2xs">
          <div className="flex items-center gap-2 border-b border-slate-100 dark:border-slate-800 pb-4 mb-5">
            <UploadCloud className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              CSV Dataset Ingestion (FR-02, FR-03, FR-04)
            </h2>
          </div>

          <form onSubmit={handleUploadSubmit} className="space-y-4" noValidate>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Dataset Type */}
              <div>
                <label
                  htmlFor="dataset_type"
                  className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                >
                  Dataset Type <span className="text-rose-500">*</span>
                </label>
                <select
                  id="dataset_type"
                  value={datasetType}
                  onChange={(e) => setDatasetType(e.target.value as DatasetType)}
                  className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="assets">assets.csv (Asset Inventory)</option>
                  <option value="vulnerabilities">vulnerabilities.csv (CVE & Exploit Findings)</option>
                  <option value="incident_assumptions">incident_assumptions.csv (Loss & Frequency Scenarios)</option>
                </select>
              </div>

              {/* Data Honesty Label (Required, no default) */}
              <div>
                <label
                  htmlFor="data_label"
                  className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                >
                  Data Provenance Label <span className="text-rose-500">* (Required)</span>
                </label>
                <select
                  id="data_label"
                  value={dataLabel}
                  onChange={(e) => setDataLabel(e.target.value as DataLabel)}
                  required
                  className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                >
                  <option value="" disabled>
                    -- Select provenance label (required) --
                  </option>
                  <option value="observed">observed (Real telemetry from enterprise tools)</option>
                  <option value="user_provided">user_provided (Human input or organizational assumption)</option>
                  <option value="synthetic">synthetic (Generated / benchmark test data)</option>
                  <option value="predicted">predicted (Machine learning inferred metric)</option>
                </select>
              </div>

              {/* Source Name */}
              <div>
                <label
                  htmlFor="source_name"
                  className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                >
                  Source Name <span className="text-rose-500">*</span>
                </label>
                <input
                  id="source_name"
                  type="text"
                  value={sourceName}
                  onChange={(e) => setSourceName(e.target.value)}
                  placeholder="e.g. AssetManager, Tenable Scanner"
                  required
                  className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              {/* Source Type */}
              <div>
                <label
                  htmlFor="source_type"
                  className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
                >
                  Source Category Type <span className="text-rose-500">*</span>
                </label>
                <input
                  id="source_type"
                  type="text"
                  value={sourceType}
                  onChange={(e) => setSourceType(e.target.value)}
                  placeholder="e.g. asset_inventory, scanner, edr"
                  required
                  className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            {/* File Picker */}
            <div>
              <label
                htmlFor="file_input"
                className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1"
              >
                CSV File <span className="text-rose-500">*</span> (Max 10 MB, UTF-8 encoded)
              </label>
              <div className="flex items-center gap-3">
                <input
                  ref={fileInputRef}
                  id="file_input"
                  type="file"
                  accept=".csv,text/csv"
                  onChange={handleFileChange}
                  className="block w-full text-xs text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100 cursor-pointer"
                />
              </div>
              {file && (
                <p className="mt-1 text-xs text-emerald-600 font-medium">
                  Selected: {file.name} ({(file.size / 1024).toFixed(1)} KB)
                </p>
              )}
              {fileError && (
                <p className="mt-1 text-xs text-rose-600 font-medium" role="alert">
                  {fileError}
                </p>
              )}
            </div>

            {/* Ingestion Policy Checkbox */}
            <div className="pt-2">
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={allowPartial}
                  onChange={(e) => setAllowPartial(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <span className="text-xs text-slate-600 dark:text-slate-400">
                  <strong>Allow partial ingestion:</strong> When checked, valid rows are imported into the inventory even if some rows contain validation errors. When unchecked (default), ingestion is atomic.
                </span>
              </label>
            </div>

            {/* Submit Button */}
            <div className="pt-2">
              <button
                type="submit"
                disabled={isUploading}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-md bg-indigo-600 px-5 py-2 text-xs font-semibold text-white shadow-2xs hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:ring-offset-2 transition-colors"
              >
                {isUploading ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    <span>Validating & Ingesting Dataset...</span>
                  </>
                ) : (
                  <>
                    <UploadCloud className="h-4 w-4" />
                    <span>Upload & Ingest Dataset</span>
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Error Banner */}
          {uploadError && (
            <div className="mt-5 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2" role="alert">
              <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{uploadError}</span>
            </div>
          )}
        </div>

        {/* Source Status & Telemetry Connectors (1 col) */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-2xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <Server className="h-5 w-5 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Integration Connectors (FR-22, FR-32)
                </h2>
              </div>
              <button
                onClick={reloadData}
                disabled={sourcesLoading}
                className="p-1 text-slate-400 hover:text-slate-600 rounded"
                title="Refresh connectors"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${sourcesLoading ? "animate-spin" : ""}`} />
              </button>
            </div>

            {sourcesLoading ? (
              <p className="text-xs text-slate-500">Checking connector health...</p>
            ) : sourcesError ? (
              <p className="text-xs text-rose-600">{sourcesError}</p>
            ) : (
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="p-2 rounded bg-slate-50 dark:bg-slate-800 border border-slate-100 dark:border-slate-700">
                    <span className="text-[10px] uppercase text-slate-400">Total</span>
                    <p className="text-base font-bold text-slate-800 dark:text-slate-100">
                      {sourcesHealth?.total_sources || 0}
                    </p>
                  </div>
                  <div className="p-2 rounded bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-100 dark:border-emerald-800">
                    <span className="text-[10px] uppercase text-emerald-600">Active</span>
                    <p className="text-base font-bold text-emerald-700 dark:text-emerald-300">
                      {sourcesHealth?.connected_count || 0}
                    </p>
                  </div>
                  <div className="p-2 rounded bg-slate-50 dark:bg-slate-800 border border-slate-100 dark:border-slate-700">
                    <span className="text-[10px] uppercase text-slate-400">Offline</span>
                    <p className="text-base font-bold text-slate-600">
                      {sourcesHealth?.disconnected_count || 0}
                    </p>
                  </div>
                </div>

                <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800 max-h-60 overflow-y-auto">
                  {sourcesHealth?.sources.map((src) => (
                    <div key={src.source_id} className="py-2 flex items-center justify-between text-xs">
                      <div>
                        <p className="font-semibold text-slate-800 dark:text-slate-200">{src.name}</p>
                        <p className="text-[11px] text-slate-400">{src.source_type}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {src.is_mock && (
                          <span className="px-1.5 py-0.5 rounded text-[10px] bg-slate-100 text-slate-500 font-mono">
                            Mock
                          </span>
                        )}
                        <span
                          className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                            src.status === "connected"
                              ? "text-emerald-600"
                              : src.status === "error"
                              ? "text-rose-600"
                              : "text-slate-400"
                          }`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              src.status === "connected"
                                ? "bg-emerald-500"
                                : src.status === "error"
                                ? "bg-rose-500"
                                : "bg-slate-400"
                            }`}
                          />
                          {src.status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-500">
            <Clock className="inline h-3 w-3 mr-1" />
            Automatic ingestion runs daily with change detection.
          </div>
        </div>
      </div>

      {/* Upload Result Panel */}
      {uploadResult && (
        <section
          aria-label="Upload Validation and Ingestion Results"
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xs space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
            <div className="flex items-center gap-3">
              {uploadResult.status === "accepted" ? (
                <CheckCircle2 className="h-6 w-6 text-emerald-600" />
              ) : uploadResult.status === "accepted_with_warnings" ? (
                <FileWarning className="h-6 w-6 text-amber-500" />
              ) : (
                <AlertCircle className="h-6 w-6 text-rose-600" />
              )}
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">
                  Ingestion Status:{" "}
                  <span
                    className={
                      uploadResult.status === "accepted"
                        ? "text-emerald-600 uppercase"
                        : uploadResult.status === "accepted_with_warnings"
                        ? "text-amber-600 uppercase"
                        : "text-rose-600 uppercase"
                    }
                  >
                    {uploadResult.status.replace("_", " ")}
                  </span>
                </h3>
                <p className="text-xs text-slate-500">
                  {uploadResult.message ||
                    (uploadResult.status === "duplicate_dataset"
                      ? "Identical file contents previously ingested. Duplicate import was rejected without rewriting history."
                      : "Dataset verification completed.")}
                </p>
              </div>
            </div>

            {uploadResult.source_metadata && (
              <div className="flex items-center gap-2">
                <DataLabelBadge label={uploadResult.source_metadata.data_label} />
                <span className="font-mono text-xs text-slate-500">
                  v{uploadResult.source_metadata.dataset_version}
                </span>
              </div>
            )}
          </div>

          {/* Metrics summary */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="rounded-lg bg-slate-50 dark:bg-slate-800 p-3 border border-slate-100 dark:border-slate-700">
              <span className="text-xs text-slate-500">Rows Received</span>
              <p className="text-lg font-bold text-slate-800 dark:text-slate-100">
                {uploadResult.rows_received}
              </p>
            </div>
            <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950/40 p-3 border border-emerald-100 dark:border-emerald-800">
              <span className="text-xs text-emerald-700 dark:text-emerald-300">Rows Accepted</span>
              <p className="text-lg font-bold text-emerald-800 dark:text-emerald-200">
                {uploadResult.rows_accepted}
              </p>
            </div>
            <div className="rounded-lg bg-rose-50 dark:bg-rose-950/40 p-3 border border-rose-100 dark:border-rose-800">
              <span className="text-xs text-rose-700 dark:text-rose-300">Rows Rejected</span>
              <p className="text-lg font-bold text-rose-800 dark:text-rose-200">
                {uploadResult.rows_rejected}
              </p>
            </div>
            <div className="rounded-lg bg-amber-50 dark:bg-amber-950/40 p-3 border border-amber-100 dark:border-amber-800">
              <span className="text-xs text-amber-700 dark:text-amber-300">Total Errors / Warnings</span>
              <p className="text-lg font-bold text-amber-800 dark:text-amber-200">
                {uploadResult.total_errors} / {uploadResult.total_warnings}
              </p>
            </div>
          </div>

          {/* Warnings List */}
          {uploadResult.warnings && uploadResult.warnings.length > 0 && (
            <div className="p-3 bg-amber-50/70 border border-amber-200 rounded-lg text-xs space-y-1">
              <p className="font-semibold text-amber-900">Ingestion Warnings:</p>
              <ul className="list-disc list-inside text-amber-800 space-y-0.5">
                {uploadResult.warnings.map((w, i) => {
                  if (typeof w === "string") {
                    return <li key={i}>{w}</li>;
                  }
                  const loc = w.row_number ? `Row ${w.row_number}` : "";
                  const col = w.column ? `[${w.column}]` : "";
                  const prefix = [loc, col].filter(Boolean).join(" ");
                  return (
                    <li key={i}>
                      {prefix && <span className="font-mono font-semibold mr-1">{prefix}:</span>}
                      <span>{w.message}</span>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          {/* Errors Table */}
          {uploadResult.errors && uploadResult.errors.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-rose-700">
                  Validation Errors ({uploadResult.errors.length}
                  {uploadResult.total_errors > uploadResult.errors.length
                    ? `, capped at ${uploadResult.errors.length} of ${uploadResult.total_errors}`
                    : ""}
                  )
                </h4>
                {uploadResult.total_errors > 200 && (
                  <span className="text-[11px] text-slate-500 italic">
                    Note: Error report is capped at 200 items per PRD specification.
                  </span>
                )}
              </div>
              <div className="max-h-60 overflow-y-auto border border-rose-200 rounded-md">
                <table className="w-full text-left text-xs">
                  <thead className="bg-rose-50 text-[11px] text-rose-900 font-semibold border-b border-rose-200">
                    <tr>
                      <th className="px-3 py-2">Row #</th>
                      <th className="px-3 py-2">Column</th>
                      <th className="px-3 py-2">Code</th>
                      <th className="px-3 py-2">Error & How to Fix</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-rose-100 text-slate-800 bg-white">
                    {uploadResult.errors.map((err, i) => (
                      <tr key={i} className="hover:bg-rose-50/40">
                        <td className="px-3 py-2 font-mono text-slate-600">
                          {err.row_number ?? "File"}
                        </td>
                        <td className="px-3 py-2 font-mono text-indigo-700">
                          {err.column ?? "-"}
                        </td>
                        <td className="px-3 py-2 font-mono text-slate-500">
                          {err.code}
                        </td>
                        <td className="px-3 py-2 text-rose-800">
                          {err.message}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Dataset Audit History */}
      <section aria-label="Dataset Provenance History" className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Dataset Provenance & Audit History (FR-04)
            </h2>
          </div>
          <button
            onClick={reloadData}
            disabled={datasetsLoading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs text-slate-700 dark:text-slate-200 hover:bg-slate-50 font-medium"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${datasetsLoading ? "animate-spin" : ""}`} />
            <span>Refresh History</span>
          </button>
        </div>

        {datasetsLoading ? (
          <StateView state="loading" title="Loading dataset provenance audit trail..." />
        ) : datasetsError ? (
          <StateView
            state="error"
            title="Failed to load dataset history"
            message={datasetsError}
            onRetry={reloadData}
          />
        ) : datasets.length === 0 ? (
          <StateView
            state="empty"
            title="No datasets imported yet"
            message="Use the upload form above to ingest your first assets, vulnerabilities, or loss assumptions CSV dataset."
          />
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
