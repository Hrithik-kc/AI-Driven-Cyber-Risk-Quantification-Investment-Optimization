"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { apiClient } from "@/lib/api/client";
import { Building2, Users, Shield, Plus, CheckCircle, AlertTriangle, Key, RefreshCw, LogOut } from "lucide-react";

interface Tenant {
  tenant_id: string;
  name: string;
  slug: string;
  status: string;
  tier: string;
  created_at: string;
}

interface UserItem {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

export default function SuperAdminPage() {
  const { user, logout } = useAuth();
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [users, setUsers] = useState<UserItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [newOrgName, setNewOrgName] = useState("");
  const [newOrgSlug, setNewOrgSlug] = useState("");
  const [newOrgTier, setNewOrgTier] = useState("enterprise");
  const [message, setMessage] = useState<string | null>(null);

  const fetchData = async () => {
    setIsLoading(true);
    try {
      const [tenantsRes, usersRes] = await Promise.allSettled([
        apiClient<{ tenants: Tenant[]; total: number }>("api/v1/tenants?page_size=50"),
        apiClient<{ users: UserItem[]; total: number }>("api/v1/users?page_size=50"),
      ]);

      if (tenantsRes.status === "fulfilled") {
        setTenants(tenantsRes.value.tenants || []);
      }
      if (usersRes.status === "fulfilled") {
        setUsers(usersRes.value.users || []);
      }
    } catch {
      // Fallback
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrgName || !newOrgSlug) return;

    try {
      await apiClient("api/v1/tenants", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newOrgName,
          slug: newOrgSlug,
          tier: newOrgTier,
        }),
      });
      setMessage(`Organization '${newOrgName}' successfully provisioned.`);
      setNewOrgName("");
      setNewOrgSlug("");
      fetchData();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setMessage(`Error: ${err.message}`);
      }
    }
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface p-6 lg:p-8">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-outline pb-4 mb-8 gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Shield className="h-6 w-6 text-primary" />
            <h1 className="font-label text-label-xl font-bold tracking-wider text-on-surface">
              SUPER ADMIN PORTAL
            </h1>
          </div>
          <p className="font-label text-label-sm text-on-surface-variant">
            Multi-Tenant Enterprise Administration & Global Platform Control
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <div className="font-label text-label-sm font-semibold text-primary">
              {user?.email || "admin@cyberrisk.local"}
            </div>
            <div className="font-mono text-label-xs text-on-surface-variant">
              ROLE: SUPER_ADMIN
            </div>
          </div>
          <button
            type="button"
            onClick={fetchData}
            className="p-2 border border-outline rounded-xs bg-surface-container hover:text-primary transition-colors"
            title="Refresh"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
          <Link
            href="/overview"
            className="px-3 py-1.5 border border-outline rounded-xs bg-surface-container hover:border-primary font-label text-label-sm"
          >
            Cyber Risk Portal
          </Link>
          <button
            type="button"
            onClick={() => logout()}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-error-container text-on-error-container border border-error rounded-xs font-label text-label-sm hover:opacity-90"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Logout</span>
          </button>
        </div>
      </div>

      {message && (
        <div className="mb-6 p-3 bg-primary-container border border-primary text-on-primary-container rounded-xs font-label text-label-sm">
          {message}
        </div>
      )}

      {/* Overview Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Total Organizations</span>
            <Building2 className="h-5 w-5 text-primary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{tenants.length}</div>
          <div className="text-label-xs text-primary mt-1 font-label">Active Logical Partitions</div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Global Users</span>
            <Users className="h-5 w-5 text-secondary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{users.length}</div>
          <div className="text-label-xs text-secondary mt-1 font-label">Multi-User RBAC Identities</div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase">Security Enforcement</span>
            <Key className="h-5 w-5 text-primary" />
          </div>
          <div className="text-base font-bold font-mono text-on-surface">PBKDF2 + JWT-HS256</div>
          <div className="text-label-xs text-on-surface-variant mt-1 font-label">Token Blocklist Active</div>
        </div>
      </div>

      {/* Main Grid: Tenants Table and Provision Form */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
        {/* Tenants List */}
        <div className="lg:col-span-2 bg-surface-container-low border border-outline rounded-xs p-5">
          <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
            <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
              MANAGED ORGANIZATIONS (TENANTS)
            </h2>
            <span className="font-mono text-label-xs text-on-surface-variant">
              COUNT: {tenants.length}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left font-body text-body-sm">
              <thead className="border-b border-outline-variant font-label text-label-xs text-on-surface-variant uppercase">
                <tr>
                  <th className="pb-2">Tenant ID</th>
                  <th className="pb-2">Organization Name</th>
                  <th className="pb-2">Slug</th>
                  <th className="pb-2">Tier</th>
                  <th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant font-mono text-label-sm">
                {tenants.map((t) => (
                  <tr key={t.tenant_id} className="hover:bg-surface-container">
                    <td className="py-2.5 text-primary font-semibold">{t.tenant_id}</td>
                    <td className="py-2.5 font-body text-on-surface">{t.name}</td>
                    <td className="py-2.5 text-on-surface-variant">{t.slug}</td>
                    <td className="py-2.5 uppercase text-label-xs">{t.tier}</td>
                    <td className="py-2.5">
                      <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary-container text-on-primary-container">
                        {t.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Provision New Organization Form */}
        <div className="bg-surface-container-low border border-outline rounded-xs p-5">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface border-b border-outline-variant pb-3 mb-4">
            PROVISION NEW TENANT
          </h2>
          <form onSubmit={handleCreateTenant} className="space-y-4 font-label text-label-sm">
            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Organization Name
              </label>
              <input
                type="text"
                required
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                placeholder="Acme Financial Corp"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Slug (URL-Safe)
              </label>
              <input
                type="text"
                required
                value={newOrgSlug}
                onChange={(e) => setNewOrgSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))}
                placeholder="acme-corp"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface font-mono placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1">
                Subscription Tier
              </label>
              <select
                value={newOrgTier}
                onChange={(e) => setNewOrgTier(e.target.value)}
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="standard">Standard</option>
                <option value="enterprise">Enterprise</option>
              </select>
            </div>

            <button
              type="submit"
              className="w-full py-2 bg-primary text-on-primary font-semibold rounded-xs hover:bg-primary/90 flex items-center justify-center gap-1.5 transition-colors"
            >
              <Plus className="h-4 w-4" />
              <span>Provision Organization</span>
            </button>
          </form>
        </div>
      </div>

      {/* Global Users Table */}
      <div className="bg-surface-container-low border border-outline rounded-xs p-5">
        <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
            GLOBAL USER IDENTITIES & RBAC ROLES
          </h2>
          <span className="font-mono text-label-xs text-on-surface-variant">
            COUNT: {users.length}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-body text-body-sm">
            <thead className="border-b border-outline-variant font-label text-label-xs text-on-surface-variant uppercase">
              <tr>
                <th className="pb-2">User ID</th>
                <th className="pb-2">Email</th>
                <th className="pb-2">Full Name</th>
                <th className="pb-2">Assigned Role</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant font-mono text-label-sm">
              {users.map((u) => (
                <tr key={u.user_id} className="hover:bg-surface-container">
                  <td className="py-2.5 text-primary">{u.user_id}</td>
                  <td className="py-2.5 font-body text-on-surface">{u.email}</td>
                  <td className="py-2.5 font-body text-on-surface-variant">{u.full_name}</td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded-xs text-[11px] bg-secondary-container text-on-secondary-container font-semibold">
                      {u.role}
                    </span>
                  </td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary-container text-on-primary-container">
                      {u.is_active ? "ACTIVE" : "INACTIVE"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
