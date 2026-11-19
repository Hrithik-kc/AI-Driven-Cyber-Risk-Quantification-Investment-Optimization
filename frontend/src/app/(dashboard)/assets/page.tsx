"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Server,
  ShieldAlert,
  Globe,
  Coins,
  Search,
  Filter,
  RefreshCw,
  Eye,
  X,
} from "lucide-react";
import { listAssets, getAsset, AssetRecordItem } from "@/lib/api/assets";
import { MetricCard } from "@/components/ui/MetricCard";
import { DataTable, Column } from "@/components/tables/DataTable";
import { DataLabelBadge } from "@/components/status/DataLabelBadge";
import { StateView } from "@/components/status/StateView";
import { formatINR } from "@/lib/format";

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

  // Selected asset detail modal
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [assetDetail, setAssetDetail] = useState<(AssetRecordItem & { vulnerabilities?: any[] }) | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const fetchAssets = useCallback(async () => {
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
      setAssets(res.assets || []);
      setTotalCount(res.total || res.assets?.length || 0);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load assets";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [criticalityFilter, typeFilter, exposedFilter]);

  useEffect(() => {
    fetchAssets();
  }, [fetchAssets]);

  const viewAssetDetail = async (assetId: string) => {
    setSelectedAssetId(assetId);
    setDetailLoading(true);
    try {
      const data = await getAsset(assetId);
      setAssetDetail(data);
    } catch (err) {
      console.error("Failed to load asset details", err);
    } finally {
      setDetailLoading(false);
    }
  };

  const filteredAssets = useMemo(() => {
    if (!search.trim()) return assets;
    const term = search.toLowerCase();
    return assets.filter(
      (a) =>
        a.asset_id.toLowerCase().includes(term) ||
        a.asset_type.toLowerCase().includes(term) ||
        (a.owner && a.owner.toLowerCase().includes(term)) ||
        (a.service_id && a.service_id.toLowerCase().includes(term))
    );
  }, [assets, search]);

  const totalValue = useMemo(() => {
    return assets.reduce((sum, a) => sum + (a.asset_value_inr || 0), 0);
  }, [assets]);

  const criticalCount = useMemo(() => {
    return assets.filter((a) => a.criticality === "Critical").length;
  }, [assets]);

  const exposedCount = useMemo(() => {
    return assets.filter((a) => a.internet_exposed).length;
  }, [assets]);

  const columns: Column<AssetRecordItem>[] = [
    {
      key: "asset_id",
      header: "Asset ID",
      sortable: true,
      render: (row) => (
        <button
          onClick={() => viewAssetDetail(row.asset_id)}
          className="font-mono font-medium text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1.5"
        >
          <Server className="h-3.5 w-3.5 text-slate-400" />
          {row.asset_id}
        </button>
      ),
    },
    {
      key: "asset_type",
      header: "Type",
      sortable: true,
      render: (row) => (
        <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
          {row.asset_type}
        </span>
      ),
    },
    {
      key: "criticality",
      header: "Criticality",
      sortable: true,
      render: (row) => {
        const crit = row.criticality?.toLowerCase();
        const colors =
          crit === "critical"
            ? "bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-400 border-rose-200 dark:border-rose-900"
            : crit === "high"
            ? "bg-amber-100 dark:bg-amber-950/70 text-amber-700 dark:text-amber-400 border-amber-200 dark:border-amber-900"
            : crit === "medium"
            ? "bg-blue-100 dark:bg-blue-950/70 text-blue-700 dark:text-blue-400 border-blue-200 dark:border-blue-900"
            : "bg-emerald-100 dark:bg-emerald-950/70 text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-900";
        return (
          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border ${colors}`}>
            {row.criticality}
          </span>
        );
      },
    },
    {
      key: "asset_value_inr",
      header: "Value (INR)",
      sortable: true,
      align: "right",
      render: (row) => (
        <span className="font-mono font-medium text-slate-900 dark:text-slate-100">
          {formatINR(row.asset_value_inr)}
        </span>
      ),
    },
    {
      key: "internet_exposed",
      header: "Exposed",
      sortable: true,
      align: "center",
      render: (row) =>
        row.internet_exposed ? (
          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 dark:text-rose-400">
            <Globe className="h-3 w-3" /> Yes
          </span>
        ) : (
          <span className="text-[11px] text-slate-400 dark:text-slate-500">Internal</span>
        ),
    },
    {
      key: "owner",
      header: "Owner",
      render: (row) => row.owner || <span className="text-slate-400">Unassigned</span>,
    },
    {
      key: "service_id",
      header: "Service",
      render: (row) => row.service_id || <span className="text-slate-400">None</span>,
    },
    {
      key: "data_label",
      header: "Provenance",
      render: (row) => <DataLabelBadge label={row.data_label} />,
    },
    {
      key: "actions",
      header: "Action",
      align: "center",
      render: (row) => (
        <button
          onClick={() => viewAssetDetail(row.asset_id)}
          className="p-1 rounded text-slate-400 hover:text-indigo-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          title="Inspect Asset"
        >
          <Eye className="h-4 w-4" />
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Asset Inventory
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Enterprise hardware, cloud instances, and services assessed for financial exposure (FR-06).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => fetchAssets()}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 shadow-2xs transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Assets"
          value={String(totalCount)}
          subtitle="Monitored in inventory"
          dataLabel="observed"
        />
        <MetricCard
          title="Critical Assets"
          value={String(criticalCount)}
          subtitle="Tier-1 business impact"
          dataLabel="observed"
        />
        <MetricCard
          title="Internet Exposed"
          value={String(exposedCount)}
          subtitle="Public perimeter surfaces"
          dataLabel="observed"
        />
        <MetricCard
          title="Total Replacement Value"
          value={formatINR(totalValue)}
          subtitle="Enterprise capital exposure"
          dataLabel="user_provided"
        />
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between p-4 bg-white dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search by Asset ID, type, owner, service..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-hidden focus:ring-1 focus:ring-indigo-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Filter className="h-3.5 w-3.5" />
            <span>Filters:</span>
          </div>

          <select
            value={criticalityFilter}
            onChange={(e) => setCriticalityFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">All Criticalities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">All Asset Types</option>
            <option value="Server">Server</option>
            <option value="Database">Database</option>
            <option value="Endpoint">Endpoint</option>
            <option value="Cloud">Cloud Resource</option>
          </select>

          <select
            value={exposedFilter}
            onChange={(e) => setExposedFilter(e.target.value)}
            className="px-2.5 py-1.5 text-xs rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 focus:outline-hidden"
          >
            <option value="all">Exposure (All)</option>
            <option value="yes">Internet-Exposed</option>
            <option value="no">Internal Only</option>
          </select>
        </div>
      </div>

      {/* Main Table View */}
      {loading ? (
        <StateView state="loading" message="Loading asset inventory records..." />
      ) : error ? (
        <StateView state="error" message={error} onRetry={fetchAssets} />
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
          caption="Asset inventory repository"
        />
      )}

      {/* Detail Modal */}
      {selectedAssetId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4">
          <div className="w-full max-w-2xl bg-white dark:bg-slate-900 rounded-xl shadow-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Server className="h-5 w-5 text-indigo-500" />
                <h3 className="font-semibold text-slate-900 dark:text-white">
                  Asset Details: {selectedAssetId}
                </h3>
              </div>
              <button
                onClick={() => setSelectedAssetId(null)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {detailLoading ? (
                <StateView state="loading" message="Fetching asset specifications..." />
              ) : assetDetail ? (
                <>
                  <div className="grid grid-cols-2 gap-4 text-xs">
                    <div>
                      <span className="text-slate-400 block">Criticality</span>
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {assetDetail.criticality}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Replacement Value</span>
                      <span className="font-semibold font-mono text-slate-900 dark:text-white">
                        {formatINR(assetDetail.asset_value_inr)}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Internet Exposed</span>
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {assetDetail.internet_exposed ? "Yes (Public Interface)" : "No (Internal)"}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Owner / Team</span>
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {assetDetail.owner || "Unassigned"}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Business Service</span>
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {assetDetail.service_id || "None"}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 block">Provenance</span>
                      <DataLabelBadge label={assetDetail.data_label} />
                    </div>
                  </div>

                  <div className="border-t border-slate-200 dark:border-slate-800 pt-4 mt-4">
                    <h4 className="text-xs font-semibold text-slate-700 dark:text-slate-300 mb-2">
                      Associated Vulnerabilities ({assetDetail.vulnerabilities?.length || 0})
                    </h4>
                    {assetDetail.vulnerabilities && assetDetail.vulnerabilities.length > 0 ? (
                      <div className="space-y-1.5 max-h-48 overflow-y-auto">
                        {assetDetail.vulnerabilities.map((v: any, idx: number) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between p-2 rounded bg-slate-50 dark:bg-slate-950 text-xs border border-slate-100 dark:border-slate-800"
                          >
                            <span className="font-mono text-indigo-600 dark:text-indigo-400 font-medium">
                              {v.cve_id}
                            </span>
                            <div className="flex items-center gap-2">
                              <span className="text-slate-500">CVSS {v.cvss_score ?? "N/A"}</span>
                              {v.known_exploited && (
                                <span className="px-1.5 py-0.5 text-[10px] font-semibold bg-rose-100 text-rose-700 rounded">
                                  KEV
                                </span>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400">No open vulnerabilities linked to this asset.</p>
                    )}
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-400">Asset record not found.</p>
              )}
            </div>

            <div className="px-6 py-3 bg-slate-50 dark:bg-slate-950 border-t border-slate-200 dark:border-slate-800 flex justify-end">
              <button
                onClick={() => setSelectedAssetId(null)}
                className="px-4 py-1.5 text-xs font-medium rounded-md bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-300 dark:hover:bg-slate-700 transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
