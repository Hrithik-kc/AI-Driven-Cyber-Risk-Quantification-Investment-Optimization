"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Flame,
  RefreshCw,
  ExternalLink,
  X,
} from "lucide-react";
import {
  listVulnerabilities,
  VulnerabilityRecordItem,
} from "@/lib/api/vulnerabilities";
import { DataTable, Column } from "@/components/tables/DataTable";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { formatDate } from "@/lib/format";

function renderAsciiScoreBar(score: number | null | undefined, totalSlots = 10): string {
  if (score === null || score === undefined || isNaN(score)) {
    return `[${"░".repeat(totalSlots)}]`;
  }
  const clamped = Math.max(0, Math.min(10, score));
  const filled = Math.round((clamped / 10) * totalSlots);
  const empty = Math.max(0, totalSlots - filled);
  return `[${"█".repeat(filled)}${"░".repeat(empty)}]`;
}

export default function VulnerabilitiesPage() {
  const [vulns, setVulns] = useState<VulnerabilityRecordItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [kevFilter, setKevFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");

  // Selected vulnerability for detail drawer
  const [selectedVulnKey, setSelectedVulnKey] = useState<string | null>(null);

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listVulnerabilities({
        page: 1,
        page_size: 100,
        known_exploited: kevFilter === "all" ? undefined : kevFilter === "yes",
        status: statusFilter !== "all" ? statusFilter : undefined,
        severity: severityFilter !== "all" ? severityFilter : undefined,
      });
      const fetched = res.vulnerabilities || [];
      setVulns(fetched);
      setTotalCount(res.total || fetched.length || 0);

      if (fetched.length > 0) {
        setSelectedVulnKey(`${fetched[0].cve_id}-${fetched[0].asset_id}`);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load vulnerability findings";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [kevFilter, statusFilter, severityFilter]);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const res = await listVulnerabilities({
          page: 1,
          page_size: 100,
          known_exploited: kevFilter === "all" ? undefined : kevFilter === "yes",
          status: statusFilter !== "all" ? statusFilter : undefined,
          severity: severityFilter !== "all" ? severityFilter : undefined,
        });

        if (!ignore) {
          const fetched = res.vulnerabilities || [];
          setVulns(fetched);
          setTotalCount(res.total || fetched.length || 0);

          if (fetched.length > 0) {
            setSelectedVulnKey(`${fetched[0].cve_id}-${fetched[0].asset_id}`);
          }
          setLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load vulnerability findings";
          setError(msg);
          setLoading(false);
        }
      }
    }

    void init();

    return () => {
      ignore = true;
    };
  }, [kevFilter, statusFilter, severityFilter]);

  const filteredVulns = useMemo(() => {
    if (!search.trim()) return vulns;
    const term = search.toLowerCase();
    return vulns.filter(
      (v) =>
        v.cve_id.toLowerCase().includes(term) ||
        v.asset_id.toLowerCase().includes(term) ||
        (v.source && v.source.toLowerCase().includes(term))
    );
  }, [vulns, search]);

  const kevCount = useMemo(() => {
    return vulns.filter((v) => v.known_exploited).length;
  }, [vulns]);

  const criticalCount = useMemo(() => {
    return vulns.filter((v) => (v.cvss_score || 0) >= 9.0).length;
  }, [vulns]);

  const openCount = useMemo(() => {
    return vulns.filter((v) => v.status === "open").length;
  }, [vulns]);

  const selectedVuln = useMemo(() => {
    if (!selectedVulnKey) return null;
    return vulns.find((v) => `${v.cve_id}-${v.asset_id}` === selectedVulnKey) || null;
  }, [vulns, selectedVulnKey]);

  const columns: Column<VulnerabilityRecordItem>[] = [
    {
      key: "cve_id",
      header: "CVE",
      sortable: true,
      render: (row) => {
        const isSelected = `${row.cve_id}-${row.asset_id}` === selectedVulnKey;
        return (
          <span
            className={`font-label font-bold ${
              isSelected ? "text-primary" : "text-on-surface"
            }`}
          >
            {row.cve_id}
          </span>
        );
      },
    },
    {
      key: "cvss_score",
      header: "CVSS",
      sortable: true,
      render: (row) => {
        const score = row.cvss_score ?? 0;
        const colorClass =
          score >= 9.0 ? "text-error font-bold" : score >= 7.0 ? "text-warning font-semibold" : "text-secondary";

        return (
          <span className={`font-label tabular-nums text-label-sm ${colorClass}`}>
            {renderAsciiScoreBar(score)} {score > 0 ? score.toFixed(1) : "N/A"}
          </span>
        );
      },
    },
    {
      key: "known_exploited",
      header: "KEV",
      sortable: true,
      align: "center",
      render: (row) =>
        row.known_exploited ? (
          <span className="px-gutter-xs py-gutter-xs rounded-xs bg-error-container text-on-error-container border border-error font-label text-label-sm font-bold inline-flex items-center gap-1">
            <Flame className="h-3 w-3" />
            KEV
          </span>
        ) : (
          <span className="text-on-surface-variant font-label text-label-sm">—</span>
        ),
    },
    {
      key: "asset_id",
      header: "Asset",
      sortable: true,
      render: (row) => (
        <span className="font-label text-label-sm text-on-surface font-semibold">
          {row.asset_id}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (row) => {
        const isResolved = row.status === "resolved";
        const isInProgress = row.status === "in_progress";
        const color = isResolved
          ? "bg-primary-container text-on-primary-container border-primary"
          : isInProgress
          ? "bg-warning-container text-on-warning-container border-warning"
          : "bg-error-container text-on-error-container border-error";

        return (
          <span className={`px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border uppercase font-semibold ${color}`}>
            {row.status.replace("_", " ")}
          </span>
        );
      },
    },
    {
      key: "data_label",
      header: "Provenance",
      sortable: true,
      render: (row) => <DataLabelBadge label={row.data_label} size="sm" />,
    },
    {
      key: "priority",
      header: "Priority",
      sortable: true,
      align: "right",
      render: (row) => {
        const score = row.cvss_score ?? 0;
        const isP1 = row.known_exploited || score >= 9.0;
        const isP2 = score >= 7.0;

        return (
          <span
            className={`font-label font-bold text-label-sm ${
              isP1 ? "text-error" : isP2 ? "text-warning" : "text-secondary"
            }`}
          >
            {isP1 ? "P1" : isP2 ? "P2" : "P3"}
          </span>
        );
      },
    },
  ];

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Stats Badges */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">Vulnerability Prioritization</h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            {totalCount} open CVEs ranked by financial risk contribution and exploit likelihood.
          </p>
        </div>

        <div className="flex items-center gap-gutter-sm font-label text-label-sm">
          <span className="px-gutter-sm py-gutter-xs rounded-xs bg-error-container text-on-error-container border border-error font-bold">
            {kevCount} KEV Active
          </span>
          <span className="px-gutter-sm py-gutter-xs rounded-xs bg-warning-container text-on-warning-container border border-warning">
            CISA KEV CATALOG
          </span>
          <button
            onClick={handleRefresh}
            disabled={loading}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-xs bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary transition-colors"
            title="Refresh vulnerability findings"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>$ sync findings</span>
          </button>
        </div>
      </div>

      {/* KPI Metrics Row (4 Cards) */}
      <section aria-label="Vulnerability Findings Metrics" className="grid grid-cols-2 md:grid-cols-4 gap-gutter-lg">
        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">TOTAL FINDINGS</span>
          <span className="text-headline-lg font-headline text-on-surface tabular-nums">
            {totalCount}
          </span>
          <span className="text-label-sm text-secondary">Identified across infrastructure</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">KNOWN EXPLOITED (KEV)</span>
          <span className="text-headline-lg font-headline text-error tabular-nums">
            {kevCount}
          </span>
          <span className="text-label-sm text-error">Active in-the-wild threats</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">CRITICAL SEVERITY (9.0+)</span>
          <span className="text-headline-lg font-headline text-error tabular-nums">
            {criticalCount}
          </span>
          <span className="text-label-sm text-error">Severe systemic risk</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">PENDING REMEDIATION</span>
          <span className="text-headline-lg font-headline text-warning tabular-nums">
            {openCount}
          </span>
          <span className="text-label-sm text-warning">Unresolved vulnerability findings</span>
        </div>
      </section>

      {/* Main Content + Detail Drawer Split */}
      <main className="grid grid-cols-1 xl:grid-cols-3 gap-gutter-xl min-w-0 items-start">
        {/* Left Column (Table & Filters) */}
        <div className="xl:col-span-2 flex flex-col gap-gutter-lg min-w-0">
          {/* Filter Bar */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md grid grid-cols-2 md:grid-cols-4 gap-gutter-md font-label text-label-sm">
            {/* Search */}
            <input
              type="search"
              placeholder="Filter CVE or asset..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="col-span-2 md:col-span-1 bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
            />

            {/* KEV Status */}
            <select
              value={kevFilter}
              onChange={(e) => setKevFilter(e.target.value)}
              className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
            >
              <option value="all">All KEV Status</option>
              <option value="yes">Known Exploited Only ({kevCount})</option>
              <option value="no">Not in KEV</option>
            </select>

            {/* Severity */}
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
            >
              <option value="all">All Severities</option>
              <option value="critical">Critical (9.0+)</option>
              <option value="high">High (7.0 - 8.9)</option>
              <option value="medium">Medium (4.0 - 6.9)</option>
              <option value="low">Low (0.1 - 3.9)</option>
            </select>

            {/* Status */}
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-surface-dim border border-outline rounded-xs px-gutter-sm py-gutter-xs text-on-surface focus:outline-none focus:border-primary"
            >
              <option value="all">All Statuses</option>
              <option value="open">Open ({openCount})</option>
              <option value="in_progress">In Progress</option>
              <option value="resolved">Resolved</option>
            </select>
          </div>

          {/* Interactive Table */}
          {loading ? (
            <StateView state="loading" message="Loading vulnerability registry findings..." />
          ) : error ? (
            <StateView state="error" title="Vulnerability Repository Temporarily Unavailable" message={error} onRetry={handleRefresh} />
          ) : filteredVulns.length === 0 ? (
            <StateView
              state="empty"
              title="No vulnerability findings match criteria"
              message="Try loosening filter criteria or import fresh scan data via Data Sources."
            />
          ) : (
            <DataTable
              data={filteredVulns}
              columns={columns}
              keyExtractor={(row) => `${row.cve_id}-${row.asset_id}`}
              pageSize={10}
              onRowClick={(row) => setSelectedVulnKey(`${row.cve_id}-${row.asset_id}`)}
              selectedRowKey={selectedVulnKey}
              caption="Vulnerabilities and security findings list"
            />
          )}
        </div>

        {/* Right Column: Vulnerability Detail Drawer */}
        <aside className="bg-surface-container border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-lg h-fit sticky top-20">
          <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
            <div>
              <span className="font-label text-label-sm text-tertiary uppercase">CVE DETAIL</span>
              <h2 className="font-headline text-headline-md text-on-surface truncate max-w-[240px]">
                {selectedVuln?.cve_id || "None"}
              </h2>
            </div>
            {selectedVuln && (
              <button
                type="button"
                onClick={() => setSelectedVulnKey(null)}
                aria-label="Close drawer"
                className="w-7 h-7 rounded-xs bg-surface-container-high border border-outline text-on-surface-variant hover:text-on-surface font-label text-label-sm flex items-center justify-center transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {selectedVuln ? (
            <>
              {/* Triage Note Box */}
              <div className="bg-tertiary-container/30 border border-tertiary rounded-xs p-gutter-sm font-body text-body-sm text-on-tertiary-container leading-relaxed">
                Prioritization combines <strong>CVSS v3 severity</strong>, CISA KEV active exploitation in the wild, and target asset criticality.
              </div>

              {/* Driver Contribution Breakdown */}
              <div className="flex flex-col gap-gutter-sm font-label text-label-sm">
                <h3 className="text-on-surface uppercase font-bold">Severity Driver Breakdown</h3>

                {/* CVSS Score Meter */}
                <div className="flex flex-col gap-gutter-xs">
                  <div className="flex justify-between">
                    <span className="text-on-surface-variant">CVSS Base Severity:</span>
                    <span className="tabular-nums font-bold text-on-surface">
                      {selectedVuln.cvss_score !== null && selectedVuln.cvss_score !== undefined
                        ? `${selectedVuln.cvss_score.toFixed(1)} / 10.0`
                        : "N/A"}
                    </span>
                  </div>
                  <div className="w-full bg-surface-dim h-2 rounded-xs overflow-hidden">
                    <div
                      className={`h-2 transition-all ${
                        (selectedVuln.cvss_score || 0) >= 9
                          ? "bg-error"
                          : (selectedVuln.cvss_score || 0) >= 7
                          ? "bg-warning"
                          : "bg-secondary"
                      }`}
                      style={{
                        width: `${Math.min(100, Math.max(5, ((selectedVuln.cvss_score || 0) / 10) * 100))}%`,
                      }}
                    />
                  </div>
                </div>

                {/* KEV Wild Exploitation Meter */}
                <div className="flex flex-col gap-gutter-xs">
                  <div className="flex justify-between">
                    <span className="text-on-surface-variant">CISA KEV Wild Exploitation:</span>
                    <span className={`tabular-nums font-bold ${selectedVuln.known_exploited ? "text-error" : "text-on-surface-variant"}`}>
                      {selectedVuln.known_exploited ? "+45% High Threat" : "None detected"}
                    </span>
                  </div>
                  <div className="w-full bg-surface-dim h-2 rounded-xs overflow-hidden">
                    <div
                      className={`h-2 transition-all ${selectedVuln.known_exploited ? "bg-error" : "bg-surface-container"}`}
                      style={{ width: selectedVuln.known_exploited ? "85%" : "0%" }}
                    />
                  </div>
                </div>
              </div>

              {/* Finding Specifications */}
              <div className="flex flex-col gap-gutter-xs font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-sm">
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Impacted Node:</span>
                  <span className="font-bold text-on-surface">{selectedVuln.asset_id}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Triage Status:</span>
                  <span className="font-semibold text-on-surface uppercase">{selectedVuln.status}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Detection Source:</span>
                  <span className="text-secondary">{selectedVuln.source || "Scanner"}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Reported Timestamp:</span>
                  <span className="text-on-surface">{formatDate(selectedVuln.source_date)}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span>Data Provenance:</span>
                  <DataLabelBadge label={selectedVuln.data_label} size="sm" />
                </div>
              </div>

              {/* External Advisory Link */}
              <div className="border-t border-outline-variant pt-gutter-md flex items-center justify-between">
                <a
                  href={`https://nvd.nist.gov/vuln/detail/${encodeURIComponent(selectedVuln.cve_id)}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-gutter-xs text-secondary hover:underline font-label text-label-sm"
                >
                  <span>$ nvd advisory</span>
                  <ExternalLink className="h-3 w-3" />
                </a>

                <span
                  className={`font-label text-label-sm font-bold ${
                    selectedVuln.known_exploited || (selectedVuln.cvss_score || 0) >= 9.0
                      ? "text-error"
                      : "text-warning"
                  }`}
                >
                  {selectedVuln.known_exploited || (selectedVuln.cvss_score || 0) >= 9.0 ? "P1 Immediate" : "P2 Planned"}
                </span>
              </div>
            </>
          ) : (
            <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
              Select a vulnerability finding in the table to inspect details.
            </div>
          )}
        </aside>
      </main>
    </div>
  );
}
