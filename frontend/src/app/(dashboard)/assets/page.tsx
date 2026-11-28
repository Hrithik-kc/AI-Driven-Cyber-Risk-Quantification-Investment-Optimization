"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import Link from "next/link";
import {
  Server,
  RefreshCw,
  X,
  ExternalLink,
} from "lucide-react";
import { listAssets, getAsset, AssetRecordItem } from "@/lib/api/assets";
import { DataTable, Column } from "@/components/tables/DataTable";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { formatINR } from "@/lib/format";

interface AssetWithVulns extends AssetRecordItem {
  vulnerabilities?: Array<{
    cve_id: string;
    cvss_score?: number | null;
    known_exploited?: boolean;
    status?: string;
  }>;
}

export default function AssetsPage() {
  const [assets, setAssets] = useState<AssetRecordItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [criticalityFilter, setCriticalityFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("all");
  const [exposedFilter, setExposedFilter] = useState<string>("all");
  const [labelFilter, setLabelFilter] = useState("all");

  // Selected asset detail drawer
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [assetDetail, setAssetDetail] = useState<AssetWithVulns | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const viewAssetDetail = useCallback(async (assetId: string) => {
    setSelectedAssetId(assetId);
    setDetailLoading(true);
    try {
      const data = await getAsset(assetId);
      setAssetDetail(data as AssetWithVulns);
    } catch (err) {
      console.error("Failed to load asset details", err);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listAssets({
        page: 1,
        page_size: 100,
        criticality: criticalityFilter !== "all" ? criticalityFilter : undefined,
        asset_type: typeFilter !== "all" ? typeFilter : undefined,
        internet_exposed: exposedFilter === "all" ? undefined : exposedFilter === "yes",
      });
      const fetched = res.assets || [];
      setAssets(fetched);
      setTotalCount(res.total || fetched.length || 0);
      if (fetched.length > 0) {
        setSelectedAssetId(fetched[0].asset_id);
        try {
          const detail = await getAsset(fetched[0].asset_id);
          setAssetDetail(detail as AssetWithVulns);
        } catch {
          // Non-fatal: do not block asset inventory list rendering
        }
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load assets";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [criticalityFilter, typeFilter, exposedFilter]);

  useEffect(() => {
    let ignore = false;

    async function init() {
      try {
        const res = await listAssets({
          page: 1,
          page_size: 100,
          criticality: criticalityFilter !== "all" ? criticalityFilter : undefined,
          asset_type: typeFilter !== "all" ? typeFilter : undefined,
          internet_exposed: exposedFilter === "all" ? undefined : exposedFilter === "yes",
        });

        if (!ignore) {
          const fetched = res.assets || [];
          setAssets(fetched);
          setTotalCount(res.total || fetched.length || 0);

          if (fetched.length > 0) {
            setSelectedAssetId(fetched[0].asset_id);
            try {
              const detail = await getAsset(fetched[0].asset_id);
              if (!ignore) {
                setAssetDetail(detail as AssetWithVulns);
              }
            } catch {
              // Ignore initial detail failure
            }
          }
          setLoading(false);
        }
      } catch (err: unknown) {
        if (!ignore) {
          const msg = err instanceof Error ? err.message : "Failed to load assets";
          setError(msg);
          setLoading(false);
        }
      }
    }

    void init();

    return () => {
      ignore = true;
    };
  }, [criticalityFilter, typeFilter, exposedFilter]);

  const filteredAssets = useMemo(() => {
    let result = assets;
    if (labelFilter !== "all") {
      result = result.filter(
        (a) => (a.data_label || "").toLowerCase() === labelFilter.toLowerCase()
      );
    }
    if (search.trim()) {
      const term = search.toLowerCase();
      result = result.filter(
        (a) =>
          a.asset_id.toLowerCase().includes(term) ||
          a.asset_type.toLowerCase().includes(term) ||
          (a.owner && a.owner.toLowerCase().includes(term)) ||
          (a.service_id && a.service_id.toLowerCase().includes(term))
      );
    }
    return result;
  }, [assets, search, labelFilter]);

  const totalValue = useMemo(() => {
    return assets.reduce((sum, a) => sum + (a.asset_value_inr || 0), 0);
  }, [assets]);

  const criticalCount = useMemo(() => {
    return assets.filter((a) => (a.criticality || "").toLowerCase() === "critical").length;
  }, [assets]);

  const exposedCount = useMemo(() => {
    return assets.filter((a) => a.internet_exposed).length;
  }, [assets]);

  const columns: Column<AssetRecordItem>[] = [
    {
      key: "asset_id",
      header: "Asset ID",
      sortable: true,
      render: (row) => {
        const isSelected = row.asset_id === selectedAssetId;
        return (
          <span
            className={`font-label font-bold flex items-center gap-1.5 ${
              isSelected ? "text-primary" : "text-on-surface"
            }`}
          >
            <Server className={`h-3.5 w-3.5 ${isSelected ? "text-primary" : "text-on-surface-variant"}`} />
            {row.asset_id}
          </span>
        );
      },
    },
    {
      key: "service_id",
      header: "Service",
      sortable: true,
      render: (row) => (
        <span className="font-label text-label-sm text-on-surface-variant">
          {row.service_id || "Unassigned"}
        </span>
      ),
    },
    {
      key: "criticality",
      header: "Criticality",
      sortable: true,
      render: (row) => {
        const crit = (row.criticality || "").toUpperCase();
        const isCrit = crit === "CRITICAL";
        const isHigh = crit === "HIGH";
        const isMed = crit === "MEDIUM";

        return (
          <span
            className={`px-gutter-xs py-gutter-xs rounded-xs font-label text-label-sm border font-bold ${
              isCrit
                ? "bg-error-container text-on-error-container border-error"
                : isHigh
                ? "bg-warning-container text-on-warning-container border-warning"
                : isMed
                ? "bg-secondary-container text-on-secondary-container border-secondary"
                : "bg-surface-dim text-on-surface-variant border-outline"
            }`}
          >
            {crit}
          </span>
        );
      },
    },
    {
      key: "internet_exposed",
      header: "Exposure",
      sortable: true,
      render: (row) => (
        <span
          className={`font-label text-label-sm font-semibold ${
            row.internet_exposed ? "text-warning" : "text-on-surface-variant"
          }`}
        >
          {row.internet_exposed ? "INTERNET" : "INTERNAL"}
        </span>
      ),
    },
    {
      key: "data_label",
      header: "Label",
      sortable: true,
      render: (row) => <DataLabelBadge label={row.data_label} size="sm" />,
    },
    {
      key: "asset_value_inr",
      header: "Asset Value (INR)",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-label tabular-nums text-on-surface font-semibold">
          {formatINR(row.asset_value_inr)}
        </span>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-gutter-xl min-w-0">
      {/* Title & Add Asset Row */}
      <div className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline pb-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">Asset Inventory</h1>
          <p className="font-body text-body-sm text-on-surface-variant mt-gutter-xs">
            {totalCount} active business assets with monetary valuation and exposure tags.
          </p>
        </div>

        <div className="flex items-center gap-gutter-sm">
          <Link
            href="/data-sources"
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-sm bg-primary text-on-primary font-label text-label-md border border-primary hover:bg-on-primary-container transition-colors"
          >
            <span>+ Ingest assets</span>
          </Link>
          <button
            onClick={handleRefresh}
            disabled={loading}
            className="inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-sm bg-surface-container border border-outline text-on-surface-variant hover:text-on-surface hover:border-primary font-label text-label-sm transition-colors"
            title="Refresh assets"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>$ sync inventory</span>
          </button>
        </div>
      </div>

      {/* KPI Metrics Row (4 Cards) */}
      <section aria-label="Asset Inventory Metrics" className="grid grid-cols-2 md:grid-cols-4 gap-gutter-lg">
        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">TOTAL ASSETS</span>
          <span className="text-headline-lg font-headline text-on-surface tabular-nums">
            {totalCount}
          </span>
          <span className="text-label-sm text-secondary">Monitored in inventory</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">CRITICAL ASSETS</span>
          <span className="text-headline-lg font-headline text-error tabular-nums">
            {criticalCount}
          </span>
          <span className="text-label-sm text-error">Tier-1 business impact</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">INTERNET EXPOSED</span>
          <span className="text-headline-lg font-headline text-warning tabular-nums">
            {exposedCount}
          </span>
          <span className="text-label-sm text-warning">Public perimeter surfaces</span>
        </div>

        <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md flex flex-col gap-gutter-xs font-label">
          <span className="text-on-surface-variant text-label-sm uppercase">TOTAL VALUATION</span>
          <span className="text-headline-lg font-headline text-on-surface tabular-nums">
            {formatINR(totalValue)}
          </span>
          <span className="text-label-sm text-on-surface-variant">Enterprise capital exposure</span>
        </div>
      </section>

      {/* Main Content + Detail Drawer Split */}
      <main className="grid grid-cols-1 xl:grid-cols-3 gap-gutter-xl min-w-0 items-start">
        {/* Left Column (Table & Filters) */}
        <div className="xl:col-span-2 flex flex-col gap-gutter-lg min-w-0">
          {/* Filter Bar */}
          <div className="bg-surface-container-low border border-outline rounded-sm p-gutter-md grid grid-cols-2 md:grid-cols-5 gap-gutter-md font-label text-label-sm">
            {/* Search */}
            <label className="col-span-2 md:col-span-1 flex flex-col gap-gutter-xs text-on-surface-variant">
              <span>Search</span>
              <input
                type="search"
                placeholder="Asset ID or service..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="bg-surface-dim border border-outline rounded-xs text-on-surface font-label text-label-sm px-gutter-sm py-gutter-xs focus:outline-none focus:border-primary"
              />
            </label>

            {/* Criticality */}
            <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
              <span>Criticality</span>
              <select
                value={criticalityFilter}
                onChange={(e) => setCriticalityFilter(e.target.value)}
                className="bg-surface-dim border border-outline rounded-xs text-on-surface font-label text-label-sm px-gutter-sm py-gutter-xs focus:outline-none focus:border-primary"
              >
                <option value="all">All Criticalities</option>
                <option value="Critical">CRITICAL ({criticalCount})</option>
                <option value="High">HIGH</option>
                <option value="Medium">MEDIUM</option>
                <option value="Low">LOW</option>
              </select>
            </label>

            {/* Exposure */}
            <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
              <span>Exposure</span>
              <select
                value={exposedFilter}
                onChange={(e) => setExposedFilter(e.target.value)}
                className="bg-surface-dim border border-outline rounded-xs text-on-surface font-label text-label-sm px-gutter-sm py-gutter-xs focus:outline-none focus:border-primary"
              >
                <option value="all">Any Exposure</option>
                <option value="yes">Exposed ({exposedCount})</option>
                <option value="no">Internal ({totalCount - exposedCount})</option>
              </select>
            </label>

            {/* Asset Type */}
            <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
              <span>Asset Type</span>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="bg-surface-dim border border-outline rounded-xs text-on-surface font-label text-label-sm px-gutter-sm py-gutter-xs focus:outline-none focus:border-primary"
              >
                <option value="all">All Types</option>
                <option value="Server">Server</option>
                <option value="Database">Database</option>
                <option value="Endpoint">Endpoint</option>
                <option value="Cloud">Cloud</option>
              </select>
            </label>

            {/* Data Label */}
            <label className="flex flex-col gap-gutter-xs text-on-surface-variant">
              <span>Data Label</span>
              <select
                value={labelFilter}
                onChange={(e) => setLabelFilter(e.target.value)}
                className="bg-surface-dim border border-outline rounded-xs text-on-surface font-label text-label-sm px-gutter-sm py-gutter-xs focus:outline-none focus:border-primary"
              >
                <option value="all">All Labels</option>
                <option value="observed">OBSERVED</option>
                <option value="user_provided">USER_PROVIDED</option>
                <option value="imported">IMPORTED</option>
                <option value="synthetic">SYNTHETIC</option>
              </select>
            </label>
          </div>

          {/* Interactive Table */}
          {loading ? (
            <StateView state="loading" message="Loading asset inventory records..." />
          ) : error ? (
            <StateView state="error" title="Asset Inventory Temporarily Unavailable" message={error} onRetry={handleRefresh} />
          ) : filteredAssets.length === 0 ? (
            <StateView
              state="empty"
              title="No assets match criteria"
              message="Adjust search query or filter options, or import assets via Data Sources."
            />
          ) : (
            <DataTable
              data={filteredAssets}
              columns={columns}
              keyExtractor={(row) => row.asset_id}
              pageSize={10}
              onRowClick={(row) => viewAssetDetail(row.asset_id)}
              selectedRowKey={selectedAssetId}
              caption="Asset inventory repository"
            />
          )}
        </div>

        {/* Right Column: Asset Detail Drawer */}
        <aside className="bg-surface-container border border-outline rounded-sm p-gutter-lg flex flex-col gap-gutter-lg h-fit sticky top-20">
          <div className="flex items-center justify-between border-b border-outline-variant pb-gutter-sm">
            <div>
              <span className="font-label text-label-sm text-primary uppercase">SELECTED ASSET</span>
              <h2 className="font-headline text-headline-md text-on-surface truncate max-w-[240px]">
                {selectedAssetId || "None"}
              </h2>
            </div>
            {selectedAssetId && (
              <button
                type="button"
                onClick={() => setSelectedAssetId(null)}
                aria-label="Close drawer"
                className="w-7 h-7 rounded-xs bg-surface-container-high border border-outline text-on-surface-variant hover:text-on-surface font-label text-label-sm flex items-center justify-center transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {detailLoading ? (
            <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
              Loading asset telemetry...
            </div>
          ) : assetDetail ? (
            <>
              {/* Quick stats grid */}
              <div className="grid grid-cols-2 gap-gutter-sm font-label text-label-sm">
                <div className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs">
                  <div className="text-on-surface-variant text-[11px] uppercase">Valuation (INR)</div>
                  <div className="text-on-surface text-title-md tabular-nums font-bold">
                    {formatINR(assetDetail.asset_value_inr)}
                  </div>
                </div>
                <div className="bg-surface-dim border border-outline-variant p-gutter-sm rounded-xs">
                  <div className="text-on-surface-variant text-[11px] uppercase">Data Label</div>
                  <div className="mt-0.5">
                    <DataLabelBadge label={assetDetail.data_label} size="sm" />
                  </div>
                </div>
              </div>

              {/* Asset Parameters */}
              <div className="flex flex-col gap-gutter-xs font-label text-label-sm text-on-surface-variant border-t border-outline-variant pt-gutter-sm">
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Criticality Tier:</span>
                  <span className="font-bold text-on-surface uppercase">{assetDetail.criticality}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Asset Type:</span>
                  <span className="text-on-surface">{assetDetail.asset_type}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Perimeter Exposure:</span>
                  <span className={assetDetail.internet_exposed ? "text-warning font-semibold" : "text-on-surface"}>
                    {assetDetail.internet_exposed ? "INTERNET (Public)" : "INTERNAL ONLY"}
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>Business Service:</span>
                  <span className="text-on-surface">{assetDetail.service_id || "Unassigned"}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-outline-variant/60">
                  <span>System Owner:</span>
                  <span className="text-on-surface">{assetDetail.owner || "Unassigned"}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span>Telemetry Source:</span>
                  <span className="text-secondary">{assetDetail.source}</span>
                </div>
              </div>

              {/* Linked Vulnerabilities List */}
              <div className="flex flex-col gap-gutter-xs border-t border-outline-variant pt-gutter-sm">
                <div className="flex items-center justify-between">
                  <h3 className="font-label text-label-md text-on-surface uppercase font-bold">
                    Linked Vulnerabilities ({assetDetail.vulnerabilities?.length || 0})
                  </h3>
                  <Link
                    href="/vulnerabilities"
                    className="font-label text-label-sm text-secondary hover:underline inline-flex items-center gap-1"
                  >
                    <span>View all</span>
                    <ExternalLink className="h-3 w-3" />
                  </Link>
                </div>

                <div className="bg-surface-dim border border-outline-variant rounded-xs divide-y divide-outline-variant font-label text-label-sm max-h-48 overflow-y-auto">
                  {assetDetail.vulnerabilities && assetDetail.vulnerabilities.length > 0 ? (
                    assetDetail.vulnerabilities.map((v, i) => (
                      <div key={i} className="p-gutter-sm flex items-center justify-between">
                        <span className="font-bold text-on-surface">{v.cve_id}</span>
                        <div className="flex items-center gap-gutter-xs">
                          {v.cvss_score !== null && v.cvss_score !== undefined && (
                            <span className="text-warning font-semibold">
                              CVSS {v.cvss_score.toFixed(1)}
                            </span>
                          )}
                          {v.known_exploited && (
                            <span className="px-gutter-xs py-0.5 rounded-xs bg-error-container text-on-error-container border border-error text-[10px] font-bold">
                              KEV
                            </span>
                          )}
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="p-gutter-sm text-on-surface-variant text-center">
                      No open vulnerabilities linked to this node.
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="p-gutter-xl text-center font-label text-label-sm text-on-surface-variant">
              Select an asset from the table to view parameters and linked CVEs.
            </div>
          )}
        </aside>
      </main>
    </div>
  );
}
