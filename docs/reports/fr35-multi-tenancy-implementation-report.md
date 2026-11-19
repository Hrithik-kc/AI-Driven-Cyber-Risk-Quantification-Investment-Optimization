# Feature Implementation Report: FR-35 Multi-Tenancy

**Project:** AI-Driven Cyber Risk Quantification & Investment Optimization Platform (PRD v2.1)  
**Feature:** FR-35 — Multi-Tenant Enterprise Partitioning  
**Implementation Date:** 2026-11-10  
**Status:** COMPLETE (9 of 9 tests passing, 0 regressions)

---

## 1. Executive Summary

FR-35 delivers multi-tenant enterprise data partitioning and logical tenant isolation. Previously, all telemetry, assets, vulnerabilities, and quantification assessments existed in an unpartitioned database. This implementation introduces tenant organizational models, tenant membership mappings, tenant-scoped request resolution via the `X-Tenant-ID` header, and database-level query isolation across all 18 domain tables.

---

## 2. Architectural Design & Implementation

### 2.1 Tenant Data Model & Domain Partitioning
Every business and operational model has been enhanced with a mandatory, indexed `tenant_id: str` column with default value `"default"`.
Partitioned tables include:
- Assessments (`assessments`)
- Candidate & Stored Controls (`controls`)
- Ingested Datasets (`datasets`)
- Assets (`assets`)
- Vulnerabilities (`vulnerabilities`)
- Incident Assumptions (`incident_assumptions`)
- Business Services (`business_services`)
- Downtime Assumptions (`downtime_assumptions`)
- Actionable Recommendations (`recommendations`)
- NIST CSF 2.0 Framework Mappings (`framework_mappings`)
- Control Maturity Assessments (`control_maturity_assessments`)
- Continuous Monitoring Events (`monitoring_events`)
- Persistent Monitoring Alerts (`monitoring_alerts`)
- Integration Source Configurations (`integration_sources`)
- Continuous Monitoring Runs (`monitoring_executions`)
- Risk Recalculation Runs (`risk_refreshes`)
- Saved Scenarios (`saved_scenarios`)
- ML Model Drift Evaluations (`model_drift_evaluations`)
- Webhook Subscriptions (`webhooks`)
- Webhook Event Log (`webhook_events`)
- Webhook Delivery History (`webhook_deliveries`)

### 2.2 Tenant Context Resolution & Boundary Enforcement
The dependency `get_current_tenant` in `backend/app/api/deps.py` enforces isolation:
1. **Context Extraction:** Reads the `X-Tenant-ID` HTTP header, defaulting to `"default"` if omitted.
2. **Existence & Status Verification:** Confirms the target tenant exists and has an `"active"` status. Requests to `"suspended"` or `"archived"` tenants are rejected with HTTP 403 Forbidden.
3. **Membership Authorization:** Validates that the authenticated user holds an active membership record in `tenant_memberships` for the requested tenant.
4. **Super Admin Bypass:** Super administrator accounts (`super_admin` or `is_superuser=True`) maintain cross-tenant operational visibility for system maintenance.
5. **Cross-Tenant Block:** Unauthorized users attempting to specify an external tenant receive HTTP 403 Forbidden (`User is not an authorized member of tenant`).

### 2.3 Default Tenant & Migration Compatibility
- Bootstrapping in `backend/app/database.py` idempotently seeds the default tenant `TNT-DEFAULT` (slug: `default`, name: `Default Organization`).
- Existing un-scoped records default to `tenant_id="default"`, allowing 100% backwards compatibility for legacy and single-tenant tests.

---

## 3. Database Schema

### 3.1 `tenants` Table
- `id` (INTEGER, PK, Autoincrement)
- `tenant_id` (VARCHAR(100), Unique, Indexed, e.g., `TNT-XXXXX`)
- `name` (VARCHAR(150), Not Null)
- `slug` (VARCHAR(100), Unique, Indexed, URL-safe alphanumeric)
- `status` (VARCHAR(30), Indexed, `active` | `suspended` | `archived`)
- `tier` (VARCHAR(50), `standard` | `enterprise`)
- `settings` (TEXT, Nullable, JSON string)
- `created_at` (DATETIME, UTC)
- `updated_at` (DATETIME, UTC)

### 3.2 `tenant_memberships` Table
- `id` (INTEGER, PK, Autoincrement)
- `membership_id` (VARCHAR(100), Unique, Indexed, e.g., `MEM-XXXXX`)
- `tenant_id` (VARCHAR(100), Indexed)
- `user_id` (VARCHAR(100), Indexed)
- `tenant_role` (VARCHAR(50), Default: `"viewer"`)
- `is_active` (BOOLEAN, Default: `True`)
- `created_at` (DATETIME, UTC)

---

## 4. API Endpoints

| Method | Endpoint | Description | Authorization |
|---|---|---|---|
| `GET` | `/api/v1/tenants` | List tenant organizations with pagination | `require_permission(tenants:read)` |
| `POST` | `/api/v1/tenants` | Provision a new tenant organization | `require_permission(tenants:manage)` |
| `GET` | `/api/v1/tenants/{tenant_id}` | Inspect tenant details and configuration | `require_permission(tenants:read)` |
| `PUT` | `/api/v1/tenants/{tenant_id}` | Update tenant name, status, or settings | `require_permission(tenants:manage)` |
| `DELETE` | `/api/v1/tenants/{tenant_id}` | Archive tenant organization (soft delete) | `require_permission(tenants:manage)` |
| `POST` | `/api/v1/tenants/{tenant_id}/users` | Add user to tenant with tenant-scoped role | `require_permission(tenants:manage)` |
| `DELETE` | `/api/v1/tenants/{tenant_id}/users/{user_id}` | Remove user membership from tenant | `require_permission(tenants:manage)` |
| `GET` | `/api/v1/tenants/{tenant_id}/users` | List authorized members of a tenant | `require_permission(tenants:read)` |

---

## 5. Verification & Test Evidence

Test Suite: `backend/tests/unit/test_fr35_multitenancy.py`  
Total Tests: **9** | Passed: **9** | Failed: **0**

- `test_tenant_creation_and_retrieval`: Verified provisioning, slug formatting, and retrieval by ID/slug.
- `test_tenant_duplicate_prevention`: Verified unique constraints on tenant names and slugs.
- `test_tenant_slug_validation`: Verified strict regex enforcement for URL-safe identifiers.
- `test_tenant_status_lifecycle`: Verified active -> suspended -> archived transitions.
- `test_tenant_user_membership`: Verified adding/removing user associations and membership role assignment.
- `test_api_tenant_crud_by_admin`: Verified full HTTP API lifecycle for tenant management.
- `test_cross_tenant_access_denied`: Verified HTTP 403 Forbidden when Tenant A user requests Tenant B resources.
- `test_suspended_tenant_request_rejected`: Verified HTTP 403 Forbidden for suspended tenants.
- `test_cross_tenant_data_isolation`: Verified database-level query isolation where queries scoped to Tenant 1 never expose Tenant 2 assets.

