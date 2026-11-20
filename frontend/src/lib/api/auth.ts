/**
 * Authentication and session service.
 * Manages JWT tokens, current user, tenant context, login, and logout.
 */

import { apiClient, ApiClientError } from "./client.ts";

export interface UserProfile {
  user_id: string;
  email: string;
  full_name: string;
  role: "super_admin" | "admin" | "security_analyst" | "risk_manager" | "viewer" | string;
  is_active: boolean;
  is_superuser: boolean;
  permissions: string[];
  tenant_id?: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

const STORAGE_KEYS = {
  ACCESS_TOKEN: "cyberrisk_access_token",
  REFRESH_TOKEN: "cyberrisk_refresh_token",
  USER_PROFILE: "cyberrisk_user_profile",
  TENANT_ID: "cyberrisk_tenant_id",
  PORTAL_PREF: "cyberrisk_portal_pref",
};

/**
 * Store authenticated session in localStorage / sessionStorage based on rememberMe.
 */
export function setAuthSession(data: LoginResponse, rememberMe: boolean = true): void {
  if (typeof window === "undefined") return;

  const storage = rememberMe ? localStorage : sessionStorage;
  // Clear any existing opposite storage
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);

  storage.setItem(STORAGE_KEYS.ACCESS_TOKEN, data.access_token);
  storage.setItem(STORAGE_KEYS.REFRESH_TOKEN, data.refresh_token);
  storage.setItem(STORAGE_KEYS.USER_PROFILE, JSON.stringify(data.user));

  // Determine tenant ID
  let defaultTenant = "default";
  if (data.user.tenant_id) {
    defaultTenant = data.user.tenant_id;
  }
  storage.setItem(STORAGE_KEYS.TENANT_ID, defaultTenant);
}

/**
 * Retrieve active access token.
 */
export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return (
    localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN) ||
    sessionStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN)
  );
}

/**
 * Retrieve active refresh token.
 */
export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return (
    localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN) ||
    sessionStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN)
  );
}

/**
 * Retrieve cached user profile.
 */
export function getStoredUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const raw =
    localStorage.getItem(STORAGE_KEYS.USER_PROFILE) ||
    sessionStorage.getItem(STORAGE_KEYS.USER_PROFILE);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

/**
 * Retrieve active tenant ID.
 */
export function getActiveTenantId(): string {
  if (typeof window === "undefined") return "default";
  return (
    localStorage.getItem(STORAGE_KEYS.TENANT_ID) ||
    sessionStorage.getItem(STORAGE_KEYS.TENANT_ID) ||
    "default"
  );
}

/**
 * Clear authentication session and storage.
 */
export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.USER_PROFILE);
  localStorage.removeItem(STORAGE_KEYS.TENANT_ID);

  sessionStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  sessionStorage.removeItem(STORAGE_KEYS.USER_PROFILE);
  sessionStorage.removeItem(STORAGE_KEYS.TENANT_ID);
}

/**
 * Authenticate credentials with backend.
 */
export async function loginUser(
  email: string,
  password: string,
  rememberMe: boolean = true
): Promise<LoginResponse> {
  const res = await apiClient<LoginResponse>("api/v1/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
  });

  setAuthSession(res, rememberMe);
  return res;
}

/**
 * Perform logout request and invalidate session.
 */
export async function logoutUser(): Promise<void> {
  const token = getAccessToken();
  if (token) {
    try {
      await apiClient<{ message: string }>("api/v1/auth/logout", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
    } catch {
      // Ignored for graceful logout even if token expired or offline
    }
  }
  clearAuthSession();
}

/**
 * Fetch current authenticated user profile from backend.
 */
export async function getCurrentUser(): Promise<UserProfile> {
  const token = getAccessToken();
  if (!token) {
    throw new ApiClientError({
      code: "UNAUTHENTICATED",
      message: "No access token found in session.",
      status: 401,
    });
  }

  const user = await apiClient<UserProfile>("api/v1/auth/me", {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
      "X-Tenant-ID": getActiveTenantId(),
    },
  });

  // Update storage
  if (typeof window !== "undefined") {
    const isLocal = !!localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN);
    const storage = isLocal ? localStorage : sessionStorage;
    storage.setItem(STORAGE_KEYS.USER_PROFILE, JSON.stringify(user));
  }

  return user;
}

/**
 * Determine portal redirection based on user role.
 */
export function getRoleDestination(role: string): string {
  switch (role) {
    case "super_admin":
      return "/admin/super";
    case "admin":
      return "/admin/org";
    case "security_analyst":
      return "/vulnerabilities";
    case "risk_manager":
      return "/risk-analysis";
    case "viewer":
    default:
      return "/overview";
  }
}
