"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { getRoleDestination } from "@/lib/api/auth";
import { Shield, Lock, Mail, Eye, EyeOff, AlertCircle, ArrowRight, Terminal } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();

  const [portalType, setPortalType] = useState<"admin" | "cyberrisk">("cyberrisk");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!email || !password) {
      setErrorMessage("Please enter both email and password.");
      return;
    }

    setIsLoading(true);

    try {
      const user = await login(email, password, rememberMe);

      // Validate portal selection alignment
      const isAdminRole = user.role === "super_admin" || user.role === "admin";
      if (portalType === "admin" && !isAdminRole) {
        setErrorMessage(
          `Access Denied: Account '${user.email}' possesses role '${user.role}' and is not authorized for the Administration Portal.`
        );
        return;
      }

      // Role-based redirection
      const destination = getRoleDestination(user.role);
      router.push(destination);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Authentication failed. Please verify your credentials.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleRoleFill = (targetEmail: string, targetPass: string, portal: "admin" | "cyberrisk") => {
    setEmail(targetEmail);
    setPassword(targetPass);
    setPortalType(portal);
    setErrorMessage(null);
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-surface text-on-surface">
      <div className="w-full max-w-md bg-surface-container-low border border-outline rounded-sm p-6 sm:p-8 shadow-2xl relative overflow-hidden">
        {/* Top Header */}
        <div className="flex items-center justify-between border-b border-outline-variant pb-4 mb-6">
          <div className="flex items-center gap-2">
            <div className="p-2 bg-primary/10 border border-primary/30 rounded-xs text-primary">
              <Terminal className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-label text-label-lg font-bold tracking-wider text-on-surface">
                CYBER RISK QUANT
              </h1>
              <p className="font-label text-label-xs text-on-surface-variant">
                DECISION-SUPPORT PLATFORM
              </p>
            </div>
          </div>
          <span className="font-mono text-label-xs text-primary bg-primary-container px-2 py-0.5 rounded-xs">
            SECURE ACCESS
          </span>
        </div>

        {/* Portal Selection Tabs */}
        <div className="mb-6">
          <label className="block font-label text-label-xs text-on-surface-variant uppercase tracking-wider mb-2">
            Select Portal Gateway
          </label>
          <div className="grid grid-cols-2 gap-2 p-1 bg-surface-dim border border-outline-variant rounded-xs">
            <button
              type="button"
              onClick={() => {
                setPortalType("admin");
                setErrorMessage(null);
              }}
              className={`py-2 px-3 rounded-xs font-label text-label-sm font-semibold transition-colors duration-state-change ${
                portalType === "admin"
                  ? "bg-primary text-on-primary shadow-xs"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              [ Administration ]
            </button>
            <button
              type="button"
              onClick={() => {
                setPortalType("cyberrisk");
                setErrorMessage(null);
              }}
              className={`py-2 px-3 rounded-xs font-label text-label-sm font-semibold transition-colors duration-state-change ${
                portalType === "cyberrisk"
                  ? "bg-primary text-on-primary shadow-xs"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              [ Cyber Risk ]
            </button>
          </div>
          <p className="mt-1.5 font-label text-label-xs text-on-surface-variant">
            {portalType === "admin"
              ? "Super Admin & Organization Administrator login gateway."
              : "Security Analyst, Risk Manager & Executive Decision login gateway."}
          </p>
        </div>

        {/* Error Notification */}
        {errorMessage && (
          <div
            role="alert"
            className="mb-6 p-3 bg-error-container border border-error text-on-error-container rounded-xs flex items-start gap-2.5 animate-in fade-in"
          >
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <div className="font-label text-label-sm">{errorMessage}</div>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="email-input"
              className="block font-label text-label-xs text-on-surface font-semibold uppercase tracking-wider mb-1"
            >
              Email Address
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-on-surface-variant" />
              <input
                id="email-input"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="user@cyberrisk.local"
                className="w-full bg-surface-container border border-outline rounded-xs pl-9 pr-3 py-2 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="password-input"
              className="block font-label text-label-xs text-on-surface font-semibold uppercase tracking-wider mb-1"
            >
              Password
            </label>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-on-surface-variant" />
              <input
                id="password-input"
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full bg-surface-container border border-outline rounded-xs pl-9 pr-10 py-2 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-2.5 text-on-surface-variant hover:text-on-surface focus:outline-none"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between pt-1">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                className="rounded-xs border-outline bg-surface-container text-primary focus:ring-primary focus:ring-offset-surface"
              />
              <span className="font-label text-label-xs text-on-surface-variant">
                Remember session
              </span>
            </label>
            <span className="font-mono text-label-xs text-on-surface-variant">
              AUTH: JWT-HS256
            </span>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full mt-2 py-2.5 px-4 bg-primary text-on-primary hover:bg-primary/90 font-label text-label-md font-semibold rounded-xs flex items-center justify-center gap-2 transition-colors duration-state-change focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 focus:ring-offset-surface disabled:opacity-50"
          >
            {isLoading ? (
              <span>Authenticating...</span>
            ) : (
              <>
                <span>Access System</span>
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </form>

        {/* Quick Role Fill Panel for Evaluation & Testing */}
        <div className="mt-6 pt-4 border-t border-outline-variant">
          <div className="font-label text-label-xs text-on-surface-variant font-semibold uppercase tracking-wider mb-2">
            Enterprise Role Presets (Testing)
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5 font-label text-label-xs">
            <button
              type="button"
              onClick={() => handleRoleFill("admin@cyberrisk.local", "AdminPass123!", "admin")}
              className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
            >
              <div className="font-semibold text-primary">Super Admin</div>
              <div className="text-[10px] opacity-70">admin@...</div>
            </button>
            <button
              type="button"
              onClick={() => handleRoleFill("orgadmin@cyberrisk.local", "AdminPass123!", "admin")}
              className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
            >
              <div className="font-semibold text-primary">Org Admin</div>
              <div className="text-[10px] opacity-70">orgadmin@...</div>
            </button>
            <button
              type="button"
              onClick={() => handleRoleFill("analyst@cyberrisk.local", "AnalystPass123!", "cyberrisk")}
              className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
            >
              <div className="font-semibold text-secondary">Sec Analyst</div>
              <div className="text-[10px] opacity-70">analyst@...</div>
            </button>
            <button
              type="button"
              onClick={() => handleRoleFill("riskmanager@cyberrisk.local", "RiskPass123!", "cyberrisk")}
              className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
            >
              <div className="font-semibold text-secondary">Risk Mgr</div>
              <div className="text-[10px] opacity-70">riskmanager@...</div>
            </button>
            <button
              type="button"
              onClick={() => handleRoleFill("executive@cyberrisk.local", "ExecPass123!", "cyberrisk")}
              className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
            >
              <div className="font-semibold text-secondary">Executive</div>
              <div className="text-[10px] opacity-70">executive@...</div>
            </button>
          </div>
        </div>

        {/* Footer Note */}
        <div className="mt-4 text-center font-label text-label-xs text-on-surface-variant">
          Strict Tenant Partitioning & Multi-User RBAC Active
        </div>
      </div>
    </div>
  );
}
