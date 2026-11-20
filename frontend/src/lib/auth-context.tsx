"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { useRouter, usePathname } from "next/navigation";
import {
  UserProfile,
  getStoredUser,
  getAccessToken,
  loginUser,
  logoutUser,
  getCurrentUser,
  getRoleDestination,
  getActiveTenantId,
} from "@/lib/api/auth";

interface AuthContextType {
  user: UserProfile | null;
  tenantId: string;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string, rememberMe?: boolean) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [tenantId, setTenantId] = useState<string>("default");
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Initialize session on mount
  useEffect(() => {
    try {
      const stored = getStoredUser();
      const token = getAccessToken();
      const storedTenant = getActiveTenantId();
      setTenantId(storedTenant);

      if (token && stored) {
        setUser(stored);
        // Refresh profile in background to ensure still active and permissions current
        getCurrentUser()
          .then((fresh) => {
            setUser(fresh);
          })
          .catch(() => {
            // Token expired or invalid
            setUser(null);
          })
          .finally(() => {
            setIsLoading(false);
          });
      } else {
        setIsLoading(false);
      }
    } catch {
      setIsLoading(false);
    }
  }, []);

  const login = useCallback(
    async (email: string, password: string, rememberMe: boolean = true) => {
      setIsLoading(true);
      try {
        const resp = await loginUser(email, password, rememberMe);
        setUser(resp.user);
        const tId = getActiveTenantId();
        setTenantId(tId);
        return resp.user;
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  const logout = useCallback(async () => {
    setIsLoading(true);
    try {
      await logoutUser();
      setUser(null);
      router.push("/login");
    } finally {
      setIsLoading(false);
    }
  }, [router]);

  const refreshProfile = useCallback(async () => {
    try {
      const fresh = await getCurrentUser();
      setUser(fresh);
    } catch {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        tenantId,
        isAuthenticated: !!user,
        isLoading,
        login,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
