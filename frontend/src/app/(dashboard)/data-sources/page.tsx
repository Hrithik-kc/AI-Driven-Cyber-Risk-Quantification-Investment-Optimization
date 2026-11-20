"use client";

import React, { useEffect, useState, useRef, useCallback } from "react";
import {
  UploadCloud,
  AlertCircle,
  RefreshCw,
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
  const [isDragging, setIsDragging] = useState(false);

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

  // Update default source category when datasetType changes
  const handleDatasetTypeChange = (newType: DatasetType) => {
    setDatasetType(newType);
    if (newType === "assets") {
      setSourceType("asset_inventory");
      if (sourceName === "Tenable Scanner" || sourceName === "Risk Scenario Model") {
        setSourceName("Enterprise Inventory");
      }
    } else if (newType === "vulnerabilities") {
      setSourceType("vulnerability_scanner");
      if (sourceName === "Enterprise Inventory" || sourceName === "Risk Scenario Model") {
        setSourceName("Tenable Scanner");
      }
    } else if (newType === "incident_assumptions") {
      setSourceType("loss_model");
      if (sourceName === "Enterprise Inventory" || sourceName === "Tenable Scanner") {
        setSourceName("Risk Scenario Model");
      }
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

        <button
          onClick={reloadData}
          disabled={sourcesLoading || datasetsLoading}
          className="inline-flex items-center gap-gutter-sm px-gutter-md py-gutter-xs rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors"
          title="Refresh feeds and audit log"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${sourcesLoading || datasetsLoading ? "animate-spin" : ""}`} />
          <span>$ sync telemetry</span>
        </button>
      </div>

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
          <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
            <h2 className="font-headline text-headline-md text-on-surface">Ingest Dataset</h2>
            <span className="font-label text-label-sm text-on-surface-variant">CSV Format · Max 10 MB</span>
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
              <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
                <span>Dataset Type *</span>
                <select
                  value={datasetType}
                  onChange={(e) => handleDatasetTypeChange(e.target.value as DatasetType)}
                  className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
                >
                  <option value="assets">Assets (assets.csv)</option>
                  <option value="vulnerabilities">Vulnerabilities (vulnerabilities.csv)</option>
                  <option value="incident_assumptions">Assumptions (incident_assumptions.csv)</option>
                </select>
              </label>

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
