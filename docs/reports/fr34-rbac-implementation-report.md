# Feature Implementation Report: FR-34 Multi-User Role-Based Access Control (RBAC)

**Project:** AI-Driven Cyber Risk Quantification & Investment Optimization Platform (PRD v2.1)  
**Feature:** FR-34 — Multi-User Role-Based Access Control (RBAC)  
**Implementation Date:** 2026-11-10  
**Status:** COMPLETE (13 of 13 tests passing, 0 regressions)

---

## 1. Executive Summary

FR-34 introduces enterprise authentication, identity management, and granular Role-Based Access Control (RBAC) to the platform. Previously, authentication relied exclusively on a single-tenant API key guard. With this implementation, the system supports multi-user session management, standard password hashing, stateless JWT issuance, token revocation via an active blocklist, and defense against unauthorized privilege escalation.

---

## 2. Architectural Design & Implementation

### 2.1 Cryptographic Standards & Password Hashing
- **Algorithm:** PBKDF2-HMAC-SHA256 conforming to NIST SP 800-63B guidelines.
- **Parameters:** 100,000 iterations, 16-byte cryptographically secure random salt generated via `secrets.token_bytes(16)`.
- **Hash Serialization:** `$pbkdf2-sha256$<iterations>$<salt_hex>$<hash_hex>`
- **Constant-Time Verification:** Uses `secrets.compare_digest` to prevent side-channel timing attacks.
- **Dependencies:** Standard library only (`hashlib`, `hmac`, `secrets`, `base64`). Zero external C-extension binary dependencies.

### 2.2 JWT Stateless Authentication & Token Revocation
- **Algorithm:** HS256 (HMAC with SHA-256) per RFC 7519.
- **Access Tokens:** Standard 60-minute expiration with subject (`sub`), email, role, and a unique cryptographic `jti` identifier.
- **Refresh Tokens:** Standard 7-day expiration with dedicated token type claims (`"type": "refresh"`).
- **Revocation / Blocklist:** Tokens invalidated via logout or administrative session termination are persisted in `token_blocklist`. In-flight requests presenting revoked `jti` are rejected with HTTP 401 Unauthorized.

### 2.3 Default Enterprise Roles & Permissions

| Role | Role Identifier | Capabilities & Granular Permissions |
|---|---|---|
| **Super Admin** | `super_admin` | Global system administration, user management, tenant provisioning, and full system configuration (`*`). |
| **Admin** | `admin` | Full tenant-scoped management: user administration, source integrations, risk configuration, simulations, and webhooks. |
| **Security Analyst** | `security_analyst` | Technical telemetry: asset inventory management, vulnerability discovery/resolution, security integrations, and monitoring alert triage. |
| **Risk Manager** | `risk_manager` | Quantification & governance: Monte Carlo simulations, investment optimizations, stress tests, scenario planning, and NIST CSF 2.0 mapping. |
| **Viewer** | `viewer` | Read-only executive & technical dashboard viewing, report generation, and audit log inspection. |

### 2.4 Backwards Compatibility & Dev Fallback
To ensure complete backwards compatibility with existing automated testing and prototype scripts:
- When `Authorization: Bearer <token>` is provided, strict cryptographic verification, blocklist checks, and active user validation are enforced.
- If invalid or expired tokens are supplied, the system strictly returns HTTP 401 Unauthorized.
- When no authentication header is supplied and `ENFORCE_AUTH != "true"`, the system defaults to the system administrator context, guaranteeing that existing test suites continue to execute seamlessly.

---

## 3. Database Schema

### 3.1 `users` Table
- `id` (INTEGER, PK, Autoincrement)
- `user_id` (VARCHAR(100), Unique, Indexed, e.g., `USR-XXXXX`)
- `email` (VARCHAR(255), Unique, Indexed)
- `hashed_password` (VARCHAR(255), Not Null)
- `full_name` (VARCHAR(150), Not Null)
- `role` (VARCHAR(50), Indexed, Default: `"viewer"`)
- `is_active` (BOOLEAN, Indexed, Default: `True`)
- `is_superuser` (BOOLEAN, Default: `False`)
- `created_at` (DATETIME, UTC)
- `updated_at` (DATETIME, UTC)
- `last_login_at` (DATETIME, Nullable)

### 3.2 `token_blocklist` Table
- `id` (INTEGER, PK, Autoincrement)
- `jti` (VARCHAR(100), Unique, Indexed)
- `token_type` (VARCHAR(20), Default: `"access"`)
- `user_id` (VARCHAR(100), Indexed)
- `expires_at` (DATETIME, Indexed)
- `revoked_at` (DATETIME, UTC)
- `reason` (VARCHAR(100), Nullable)

---

## 4. API Endpoints

| Method | Endpoint | Description | Authorization |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Register new user account | Public / Open |
| `POST` | `/api/v1/auth/login` | Authenticate and obtain JWT access & refresh tokens | Public |
| `POST` | `/api/v1/auth/refresh` | Renew access token via valid refresh token | Public (Valid Refresh Token) |
| `POST` | `/api/v1/auth/logout` | Revoke active access token in token blocklist | Authenticated User |
| `GET` | `/api/v1/auth/me` | Inspect current user profile and permission grants | Authenticated User |
| `POST` | `/api/v1/auth/change-password` | Update account password with old password verification | Authenticated User |
| `GET` | `/api/v1/users` | List users with pagination and role filtering | `require_permission(users:read)` |
| `POST` | `/api/v1/users` | Provision new user (prevents non-superuser escalation) | `require_permission(users:manage)` |
| `GET` | `/api/v1/users/{user_id}` | Inspect user account details | `require_permission(users:read)` |
| `PUT` | `/api/v1/users/{user_id}` | Update user profile, role, or active status | `require_permission(users:manage)` |
| `DELETE` | `/api/v1/users/{user_id}` | Deactivate or delete user account | `require_permission(users:manage)` |

---

## 5. Verification & Test Evidence

Test Suite: `backend/tests/unit/test_fr34_rbac.py`  
Total Tests: **13** | Passed: **13** | Failed: **0**

- `test_password_hashing_and_verification`: Verified PBKDF2 salting, iteration counts, and constant-time match.
- `test_password_hashing_empty_raises`: Verified empty password validation.
- `test_jwt_token_creation_and_decoding`: Verified HS256 claims (`sub`, `role`, `iat`, `exp`, `jti`).
- `test_jwt_tampering_detection`: Verified cryptographic signature verification on tampered tokens.
- `test_jwt_expired_token`: Verified expired tokens trigger validation failure.
- `test_refresh_token_type`: Verified token type segregation.
- `test_role_permissions_assignment`: Verified granular capability sets across all 5 roles.
- `test_has_permission_helper`: Verified role permission lookup logic.
- `test_user_service_registration_and_auth`: Verified user lifecycle and login tracking.
- `test_user_password_change`: Verified secure password modification with current credential check.
- `test_api_auth_register_and_login`: Verified HTTP API registration, login, and `/me` workflow.
- `test_api_auth_logout_revokes_token`: Verified JTI blocklisting rejecting post-logout requests.
- `test_rbac_guard_enforcement_and_privilege_escalation`: Verified HTTP 403 Forbidden when unauthorized roles attempt administrative operations.

