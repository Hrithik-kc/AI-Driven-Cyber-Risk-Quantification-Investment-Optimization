"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { apiClient } from "@/lib/api/client";
import {
  Building,
  Users,
  Webhook,
  ShieldCheck,
  Plus,
  RefreshCw,
  LogOut,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

interface TenantUser {
  membership_id?: string;
  user_id: string;
  email: string;
  full_name: string;
  global_role?: string;
  role?: string;
  tenant_role: string;
  joined_at?: string;
  is_active?: boolean;
}

interface WebhookItem {
  webhook_id?: string;
  id?: number | string;
  name?: string;
  target_url?: string;
  url?: string;
  events: string[] | string;
  is_active: boolean;
  created_at: string;
}

export default function OrgAdminPage() {
  const { user, tenantId, logout } = useAuth();
  const [members, setMembers] = useState<TenantUser[]>([]);
  const [webhooks, setWebhooks] = useState<WebhookItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // New member inputs
  const [memberEmail, setMemberEmail] = useState("");
  const [memberName, setMemberName] = useState("");
  const [memberPassword, setMemberPassword] = useState("Password123!");
  const [memberRole, setMemberRole] = useState("security_analyst");

  // New webhook inputs
  const [webhookUrl, setWebhookUrl] = useState("");
  const [webhookSecret, setWebhookSecret] = useState("");

  // Calculate actual statistics from tenant members list
  const roleDistribution = useMemo(() => {
    const counts: Record<string, number> = {
      admin: 0,
      security_analyst: 0,
      risk_manager: 0,
      viewer: 0,
    };
    members.forEach((m) => {
      const r = m.tenant_role || m.role || m.global_role || "viewer";
      counts[r] = (counts[r] || 0) + 1;
    });
    return counts;
  }, [members]);

  const fetchData = async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const activeTenant = tenantId || "default";

      const [membersRes, webhooksRes] = await Promise.allSettled([
        apiClient<{ tenant_id: string; members: TenantUser[] } | TenantUser[]>(
          `api/v1/tenants/${activeTenant}/users`
        ),
        apiClient<{ webhooks?: WebhookItem[]; total?: number } | WebhookItem[]>(
          "api/v1/webhooks"
        ),
      ]);

      // Normalize members response
      if (membersRes.status === "fulfilled" && membersRes.value) {
        const val = membersRes.value;
        if (Array.isArray(val)) {
          setMembers(val);
        } else if ("members" in val && Array.isArray(val.members)) {
          setMembers(val.members);
        } else {
          setMembers([]);
        }
      } else if (membersRes.status === "rejected") {
        setErrorMessage("Failed to load organization members.");
      }

      // Normalize webhooks response
      if (webhooksRes.status === "fulfilled" && webhooksRes.value) {
        const val = webhooksRes.value;
        if (Array.isArray(val)) {
          setWebhooks(val);
        } else if ("webhooks" in val && Array.isArray(val.webhooks)) {
          setWebhooks(val.webhooks);
        } else {
          setWebhooks([]);
        }
      }
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMessage(err.message);
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [tenantId]);

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMessage(null);
    setErrorMessage(null);

    const emailTrimmed = memberEmail.trim();
    if (!emailTrimmed) {
      setErrorMessage("Please provide a valid email address.");
      return;
    }

    setIsSubmitting(true);
    try {
      const activeTenant = tenantId || "default";

      // 1. Create or ensure user with active tenant association
      await apiClient("api/v1/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: emailTrimmed,
          password: memberPassword,
          full_name: memberName.trim() || "Organization Member",
          role: memberRole,
          tenant_id: activeTenant,
        }),
      });

      // 2. Clear input fields
      setMemberEmail("");
      setMemberName("");
      setMemberPassword("Password123!");
      setMemberRole("security_analyst");

      // 3. Set success notification
      setSuccessMessage(`User '${emailTrimmed}' added successfully with role '${memberRole}'.`);

      // 4. Automatically refetch member list and update statistics
      await fetchData();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Failed to provision member. Please verify credentials and role.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCreateWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!webhookUrl) return;
    setSuccessMessage(null);
    setErrorMessage(null);

    try {
      await apiClient("api/v1/webhooks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: "Organization Event Webhook",
          target_url: webhookUrl,
          url: webhookUrl,
          secret: webhookSecret || "secret_key_12345",
          events: ["*"],
          is_active: true,
        }),
      });

      setSuccessMessage(`Webhook for '${webhookUrl}' successfully configured.`);
      setWebhookUrl("");
      setWebhookSecret("");
      await fetchData();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMessage(err.message);
      }
    }
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface p-6 lg:p-8">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-outline pb-4 mb-8 gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Building className="h-6 w-6 text-primary" />
            <h1 className="font-label text-label-xl font-bold tracking-wider text-on-surface">
              ORGANIZATION ADMIN PORTAL
            </h1>
          </div>
          <p className="font-label text-label-sm text-on-surface-variant">
            Tenant Management · Scoped Access · Integration Subscriptions
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <div className="font-label text-label-sm font-semibold text-primary">
              {user?.email || "orgadmin@cyberrisk.local"}
            </div>
            <div className="font-mono text-label-xs text-on-surface-variant">
              TENANT: {(tenantId || "default").toUpperCase()}
            </div>
          </div>
          <button
            type="button"
            onClick={fetchData}
            disabled={isLoading}
            className="p-2 border border-outline rounded-xs bg-surface-container hover:text-primary transition-colors disabled:opacity-50"
            title="Refresh Organization Data"
          >
            <RefreshCw className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`} />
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

      {/* Success Notification */}
      {successMessage && (
        <div
          role="status"
          className="mb-6 p-3 bg-primary-container border border-primary text-on-primary-container rounded-xs font-label text-label-sm flex items-center gap-2 animate-in fade-in"
        >
          <CheckCircle2 className="h-4 w-4 text-primary shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Error Notification */}
      {errorMessage && (
        <div
          role="alert"
          className="mb-6 p-3 bg-error-container border border-error text-on-error-container rounded-xs font-label text-label-sm flex items-center gap-2 animate-in fade-in"
        >
          <AlertCircle className="h-4 w-4 text-error shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Metrics Bar with Real Statistics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase font-semibold">Tenant Members</span>
            <Users className="h-5 w-5 text-primary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{members.length}</div>
          <div className="text-label-xs text-on-surface-variant mt-2 font-mono flex flex-wrap gap-2">
            <span className="text-primary">{roleDistribution.admin || 0} Admin</span>
            <span>·</span>
            <span className="text-secondary">{roleDistribution.security_analyst || 0} Analyst</span>
            <span>·</span>
            <span>{roleDistribution.risk_manager || 0} Risk Mgr</span>
            <span>·</span>
            <span>{roleDistribution.viewer || 0} Exec</span>
          </div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase font-semibold">Active Webhooks</span>
            <Webhook className="h-5 w-5 text-secondary" />
          </div>
          <div className="text-2xl font-bold font-mono text-on-surface">{webhooks.length}</div>
          <div className="text-label-xs text-secondary mt-2 font-label">Outbox Event Listeners</div>
        </div>

        <div className="p-4 bg-surface-container border border-outline rounded-xs">
          <div className="flex items-center justify-between text-on-surface-variant mb-2">
            <span className="font-label text-label-sm uppercase font-semibold">Tenant Scope</span>
            <ShieldCheck className="h-5 w-5 text-primary" />
          </div>
          <div className="text-base font-bold font-mono text-primary">
            {(tenantId || "default").toUpperCase()}
          </div>
          <div className="text-label-xs text-on-surface-variant mt-2 font-label">
            Logical Partition Active · Zero Cross-Tenant Leakage
          </div>
        </div>
      </div>

      {/* Section 1: Members Table & Add Member */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
        <div className="lg:col-span-2 bg-surface-container-low border border-outline rounded-xs p-5">
          <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
            <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
              ORGANIZATION MEMBERS & ACCESS
            </h2>
            <span className="font-mono text-label-xs text-primary font-bold">
              COUNT: {members.length}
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
                {members.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-on-surface-variant font-body">
                      {isLoading ? "Loading organization members..." : "No members found in this tenant."}
                    </td>
                  </tr>
                ) : (
                  members.map((m) => {
                    const assignedRole = m.tenant_role || m.role || m.global_role || "viewer";
                    return (
                      <tr key={m.user_id} className="hover:bg-surface-container">
                        <td className="py-2.5 text-primary">{m.user_id}</td>
                        <td className="py-2.5 font-body text-on-surface font-medium">{m.email}</td>
                        <td className="py-2.5 font-body text-on-surface-variant">{m.full_name}</td>
                        <td className="py-2.5">
                          <span
                            className={`px-2 py-0.5 rounded-xs text-[11px] font-semibold uppercase ${
                              assignedRole === "admin"
                                ? "bg-primary-container text-on-primary-container"
                                : assignedRole === "security_analyst"
                                ? "bg-secondary-container text-on-secondary-container"
                                : "bg-surface-container text-on-surface"
                            }`}
                          >
                            {assignedRole.replace("_", " ")}
                          </span>
                        </td>
                        <td className="py-2.5">
                          <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary/10 text-primary border border-primary/30">
                            ACTIVE
                          </span>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Provision Member Form */}
        <div className="bg-surface-container-low border border-outline rounded-xs p-5">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface border-b border-outline-variant pb-3 mb-4">
            ADD MEMBER TO ORG
          </h2>
          <form onSubmit={handleAddMember} className="space-y-4 font-label text-label-sm">
            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Email Address
              </label>
              <input
                type="email"
                required
                value={memberEmail}
                onChange={(e) => setMemberEmail(e.target.value)}
                placeholder="analyst@domain.com"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Full Name
              </label>
              <input
                type="text"
                value={memberName}
                onChange={(e) => setMemberName(e.target.value)}
                placeholder="Jane Analyst"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Temporary Password
              </label>
              <input
                type="text"
                required
                value={memberPassword}
                onChange={(e) => setMemberPassword(e.target.value)}
                placeholder="Password123!"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface font-mono placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Role Assignment
              </label>
              <select
                value={memberRole}
                onChange={(e) => setMemberRole(e.target.value)}
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="security_analyst">Security Analyst</option>
                <option value="risk_manager">Risk Manager</option>
                <option value="viewer">Executive / Viewer</option>
                <option value="admin">Organization Admin</option>
              </select>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2 bg-primary text-on-primary font-semibold rounded-xs hover:bg-primary/90 flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              <span>{isSubmitting ? "Adding Member..." : "Add Member"}</span>
            </button>
          </form>
        </div>
      </div>

      {/* Section 2: Webhooks Configuration */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 bg-surface-container-low border border-outline rounded-xs p-5">
          <div className="flex items-center justify-between border-b border-outline-variant pb-3 mb-4">
            <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface">
              CONFIGURED WEBHOOK SUBSCRIPTIONS
            </h2>
            <span className="font-mono text-label-xs text-on-surface-variant">
              COUNT: {webhooks.length}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left font-body text-body-sm">
              <thead className="border-b border-outline-variant font-label text-label-xs text-on-surface-variant uppercase">
                <tr>
                  <th className="pb-2">ID</th>
                  <th className="pb-2">Destination URL</th>
                  <th className="pb-2">Events</th>
                  <th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant font-mono text-label-sm">
                {webhooks.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-4 text-center text-on-surface-variant font-body">
                      No webhook endpoints configured for this organization yet.
                    </td>
                  </tr>
                ) : (
                  webhooks.map((w, idx) => {
                    const idStr = w.webhook_id || String(w.id || idx + 1);
                    const targetUrl = w.target_url || w.url || "";
                    const eventsStr = Array.isArray(w.events) ? w.events.join(", ") : String(w.events || "*");
                    return (
                      <tr key={idStr} className="hover:bg-surface-container">
                        <td className="py-2.5 text-primary">#{idStr}</td>
                        <td className="py-2.5 font-mono text-on-surface">{targetUrl}</td>
                        <td className="py-2.5 text-label-xs">{eventsStr}</td>
                        <td className="py-2.5">
                          <span className="px-2 py-0.5 rounded-xs text-[11px] bg-primary-container text-on-primary-container">
                            {w.is_active ? "ACTIVE" : "DISABLED"}
                          </span>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Add Webhook Form */}
        <div className="bg-surface-container-low border border-outline rounded-xs p-5">
          <h2 className="font-label text-label-md font-bold tracking-wider text-on-surface border-b border-outline-variant pb-3 mb-4">
            REGISTER WEBHOOK
          </h2>
          <form onSubmit={handleCreateWebhook} className="space-y-4 font-label text-label-sm">
            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Target URL (HTTPS)
              </label>
              <input
                type="url"
                required
                value={webhookUrl}
                onChange={(e) => setWebhookUrl(e.target.value)}
                placeholder="https://api.mycompany.com/webhook"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <div>
              <label className="block text-label-xs text-on-surface uppercase mb-1 font-semibold">
                Signing Secret (HMAC-SHA256)
              </label>
              <input
                type="password"
                value={webhookSecret}
                onChange={(e) => setWebhookSecret(e.target.value)}
                placeholder="Optional custom secret"
                className="w-full bg-surface-container border border-outline rounded-xs px-3 py-1.5 text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>

            <button
              type="submit"
              className="w-full py-2 bg-secondary text-on-secondary font-semibold rounded-xs hover:bg-secondary/90 flex items-center justify-center gap-1.5 transition-colors"
            >
              <Plus className="h-4 w-4" />
              <span>Register Webhook</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
