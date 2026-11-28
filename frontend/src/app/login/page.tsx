"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { getRoleDestination } from "@/lib/api/auth";
import {
  Shield,
  Lock,
  Mail,
  Eye,
  EyeOff,
  AlertCircle,
  ArrowRight,
  Terminal,
  ShieldCheck,
  Building,
  KeyRound,
  ExternalLink,
} from "lucide-react";
import { Disclaimer } from "@/components/layout/Disclaimer";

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

  const handleRoleFill = (
    targetEmail: string,
    targetPass: string,
    portal: "admin" | "cyberrisk"
  ) => {
    setEmail(targetEmail);
    setPassword(targetPass);
    setPortalType(portal);
    setErrorMessage(null);
  };

  return (
    <div className="flex flex-col min-h-screen bg-surface text-on-surface">
      {/* 1. Persistent Top Disclaimer Bar (Matches Dashboard) */}
      <Disclaimer />

      {/* 2. Top Header Navigation Bar (Matches Dashboard Shell) */}
      <header className="bg-surface-container-low border-b border-outline px-gutter-lg py-gutter-sm flex items-center justify-between gap-gutter-md z-30 shrink-0 select-none">
        <div className="flex items-center gap-gutter-md">
          <Link
            href="/login"
            className="flex items-center gap-2 text-on-surface hover:text-primary transition-colors focus:outline-none focus:ring-1 focus:ring-primary rounded-xs"
          >
            <div className="p-1 bg-primary/10 border border-primary/30 rounded-xs text-primary">
              <Terminal className="h-4 w-4" />
            </div>
            <span className="font-label text-label-md font-bold tracking-wider text-on-surface uppercase">
              CyberRisk Quant
            </span>
          </Link>
          <span className="hidden sm:inline font-mono text-label-xs text-on-surface-variant bg-surface-container px-2 py-0.5 rounded-xs border border-outline-variant">
            PRD v2.1 // AUTH GATEWAY
          </span>
        </div>

        <div className="flex items-center gap-gutter-md font-label text-label-sm">
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-xs text-label-xs font-mono bg-primary-container text-on-primary-container border border-primary/20">
            <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
            READY FOR LOGIN
          </span>
        </div>
      </header>

      {/* 3. Main Workspace Area (Desktop Split Layout / Mobile Responsive Stack) */}
      <main className="flex-1 flex flex-col justify-center items-center p-gutter-md sm:p-gutter-xl min-w-0 overflow-y-auto">
        <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-stretch">
          {/* Left Column: Context & Architecture Overview (Desktop friendly, responsive on mobile) */}
          <div className="lg:col-span-5 flex flex-col justify-between bg-surface-container-low border border-outline rounded-xs p-6 shadow-xs">
            <div>
              <div className="flex items-center gap-2 text-primary font-label text-label-xs font-semibold tracking-wider uppercase mb-2">
                <ShieldCheck className="h-4 w-4" />
                Two-Portal Architecture
              </div>
              <h2 className="font-headline text-headline-sm font-bold text-on-surface tracking-tight mb-2">
                AI Cyber Risk Quantification & Investment Optimization
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant mb-6 leading-relaxed">
                Decision-support platform turning technical vulnerability signals and incident telemetry into defensible financial metrics (EAL, VaR, CVaR) with 0/1 ILP investment optimization.
              </p>

              {/* Gateway Cards */}
              <div className="space-y-3">
                <div
                  onClick={() => {
                    setPortalType("admin");
                    setErrorMessage(null);
                  }}
                  className={`p-3 rounded-xs border cursor-pointer transition-all ${
                    portalType === "admin"
                      ? "border-primary bg-primary/5 text-on-surface"
                      : "border-outline-variant bg-surface hover:border-outline text-on-surface-variant"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-label text-label-sm font-semibold flex items-center gap-1.5 text-primary">
                      <Building className="h-3.5 w-3.5" />
                      Portal 1: Administration
                    </span>
                    <span className="font-mono text-[10px] uppercase bg-surface-container px-1.5 py-0.5 rounded-xs">
                      Super & Org Admin
                    </span>
                  </div>
                  <p className="font-label text-label-xs text-on-surface-variant">
                    Multi-tenant management, user provisioning, and secure webhook orchestration.
                  </p>
                </div>

                <div
                  onClick={() => {
                    setPortalType("cyberrisk");
                    setErrorMessage(null);
                  }}
                  className={`p-3 rounded-xs border cursor-pointer transition-all ${
                    portalType === "cyberrisk"
                      ? "border-primary bg-primary/5 text-on-surface"
                      : "border-outline-variant bg-surface hover:border-outline text-on-surface-variant"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-label text-label-sm font-semibold flex items-center gap-1.5 text-secondary">
                      <Shield className="h-3.5 w-3.5" />
                      Portal 2: Cyber Risk Management
                    </span>
                    <span className="font-mono text-[10px] uppercase bg-surface-container px-1.5 py-0.5 rounded-xs">
                      Analyst & Exec
                    </span>
                  </div>
                  <p className="font-label text-label-xs text-on-surface-variant">
                    Monte Carlo simulations, vulnerability management, and budget optimization.
                  </p>
                </div>
              </div>
            </div>

            {/* Bottom Security Badges */}
            <div className="pt-6 mt-6 border-t border-outline-variant flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] text-on-surface-variant">
              <span>SECURITY: Argon2id</span>
              <span>TOKEN: JWT-HS256</span>
              <span>TENANT: Isolated</span>
            </div>
          </div>

          {/* Right Column: Authentication Card */}
          <div className="lg:col-span-7 flex flex-col justify-center bg-surface-container-low border border-outline rounded-xs p-6 sm:p-8 shadow-xs">
            {/* Form Title & Portal Selector */}
            <div className="mb-6">
              <div className="flex items-center justify-between mb-2">
                <span className="font-label text-label-xs text-on-surface-variant uppercase tracking-wider font-semibold">
                  Access Credentials
                </span>
                <span className="font-mono text-label-xs text-primary font-semibold">
                  [{portalType === "admin" ? "ADMIN PORTAL" : "RISK PORTAL"}]
                </span>
              </div>

              {/* Portal Toggle Tabs */}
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
            </div>

            {/* Error Notification */}
            {errorMessage && (
              <div
                role="alert"
                className="mb-6 p-3 bg-error-container border border-error text-on-error-container rounded-xs flex items-start gap-2.5 animate-in fade-in"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-error" />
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
                    Remember session on this device
                  </span>
                </label>
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full mt-2 py-2.5 px-4 bg-primary text-on-primary hover:bg-primary/90 font-label text-label-md font-semibold rounded-xs flex items-center justify-center gap-2 transition-colors duration-state-change focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 focus:ring-offset-surface disabled:opacity-50"
              >
                {isLoading ? (
                  <span>Authenticating Credentials...</span>
                ) : (
                  <>
                    <span>Enter {portalType === "admin" ? "Admin Portal" : "Risk Portal"}</span>
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>

            {/* Quick Role Fill Presets */}
            <div className="mt-6 pt-4 border-t border-outline-variant">
              <div className="flex items-center justify-between mb-2">
                <span className="font-label text-label-xs text-on-surface-variant font-semibold uppercase tracking-wider">
                  Test Credentials (Click to prefill)
                </span>
                <span className="font-mono text-[10px] text-on-surface-variant">SEED USERS</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5 font-label text-label-xs">
                <button
                  type="button"
                  onClick={() => handleRoleFill("admin@cyberrisk.local", "AdminPass123!", "admin")}
                  className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
                >
                  <div className="font-semibold text-primary">Super Admin</div>
                  <div className="text-[10px] opacity-75">admin@...</div>
                </button>
                <button
                  type="button"
                  onClick={() => handleRoleFill("orgadmin@cyberrisk.local", "AdminPass123!", "admin")}
                  className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-primary text-on-surface-variant hover:text-on-surface"
                >
                  <div className="font-semibold text-primary">Org Admin</div>
                  <div className="text-[10px] opacity-75">orgadmin@...</div>
                </button>
                <button
                  type="button"
                  onClick={() => handleRoleFill("analyst@cyberrisk.local", "AnalystPass123!", "cyberrisk")}
                  className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-secondary text-on-surface-variant hover:text-on-surface"
                >
                  <div className="font-semibold text-secondary">Sec Analyst</div>
                  <div className="text-[10px] opacity-75">analyst@...</div>
                </button>
                <button
                  type="button"
                  onClick={() => handleRoleFill("riskmanager@cyberrisk.local", "RiskPass123!", "cyberrisk")}
                  className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-secondary text-on-surface-variant hover:text-on-surface"
                >
                  <div className="font-semibold text-secondary">Risk Mgr</div>
                  <div className="text-[10px] opacity-75">riskmanager@...</div>
                </button>
                <button
                  type="button"
                  onClick={() => handleRoleFill("executive@cyberrisk.local", "ExecPass123!", "cyberrisk")}
                  className="p-1.5 text-left border border-outline-variant rounded-xs bg-surface-container hover:border-secondary text-on-surface-variant hover:text-on-surface col-span-2 sm:col-span-1"
                >
                  <div className="font-semibold text-secondary">Executive</div>
                  <div className="text-[10px] opacity-75">executive@...</div>
                </button>
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* 4. Terminal Status Footer Line (Matches Dashboard Shell) */}
      <footer className="bg-surface-dim border-t border-outline px-gutter-lg py-gutter-xs flex flex-wrap items-center justify-between gap-gutter-md font-label text-label-sm text-on-surface-variant shrink-0 select-none z-20">
        <div className="flex flex-wrap items-center gap-gutter-md tabular-nums">
          <span className="text-primary font-semibold">[0] SYSTEM: ACTIVE</span>
          <span className="hidden sm:inline">AUTH ENGINE: READY</span>
          <span>MODE: SECURE_LOGIN</span>
        </div>
        <div className="text-on-surface-variant text-center hidden md:block">
          PRD v2.1 Quantitative Cyber Risk Architecture
        </div>
        <div className="flex items-center gap-gutter-md">
          <span>v0.1.0</span>
          <span className="text-secondary font-mono text-label-xs">[RBAC ACTIVE]</span>
        </div>
      </footer>
    </div>
  );
}
