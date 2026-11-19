# Feature Implementation Report: FR-36 Automated Workflow Webhooks

**Project:** AI-Driven Cyber Risk Quantification & Investment Optimization Platform (PRD v2.1)  
**Feature:** FR-36 — Automated Workflow Webhooks  
**Implementation Date:** 2026-11-10  
**Status:** COMPLETE (10 of 10 tests passing, 0 regressions)

---

## 1. Executive Summary

FR-36 implements an enterprise webhook framework that dispatches real-time event notifications to external automation, SIEM, SOAR, and ticketing systems. The subsystem includes cryptographic HMAC-SHA256 signatures, replay attack mitigation, SSRF security validation blocking private and cloud instance metadata addresses, an outbox queue architecture with exponential backoff retries, and manual redelivery capabilities.

---

## 2. Architectural Design & Implementation

### 2.1 SSRF Mitigation (`validate_webhook_url`)
To prevent Server-Side Request Forgery (SSRF) vulnerabilities when invoking external webhook target URLs:
- **Protocol Restriction:** Only `http` and `https` schemes are allowed.
- **Private Network Blocking:** Prohibits loopback (`127.0.0.0/8`), RFC 1918 private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), IPv6 link-local (`fe80::/10`), and unique-local (`fc00::/7`).
- **Cloud Metadata Defense:** Hostnames and IP addresses matching cloud metadata services (`169.254.169.254` and `metadata.google.internal`) are permanently forbidden.

### 2.2 HMAC-SHA256 Signatures & Replay Protection
- **Signing Scheme:** `sha256=HMAC_SHA256(secret, f"{timestamp}.{payload_json}")`
- **Request Headers:**
  - `X-Webhook-ID`: Unique webhook identifier (`WHK-XXXXX`)
  - `X-Event-ID`: Unique event identifier (`EVT-XXXXX`)
  - `X-Event-Type`: Dot-notated domain event type (e.g. `asset.created`)
  - `X-Timestamp`: Epoch timestamp in seconds
  - `X-Signature-SHA256`: Signature string
- **Replay Protection:** Signature verification fails if timestamp drift exceeds 300 seconds (5 minutes).
- **Secret Protection:** Webhook secrets are returned in plaintext **only once** upon subscription registration. All subsequent GET and LIST operations mask the secret (e.g., `whsec_0123****4567`).

### 2.3 Supported Domain Event Types & Wildcard Matching

| Event Family | Event Type | Description |
|---|---|---|
| **Assets** | `asset.created`, `asset.updated`, `asset.deleted` | Emitted during asset inventory changes. |
| **Vulnerabilities** | `vulnerability.discovered`, `vulnerability.updated`, `vulnerability.resolved` | Emitted when CVE discoveries or remediation statuses change. |
| **Quantification** | `assessment.completed` | Emitted when a Monte Carlo simulation or risk refresh completes. |
| **Scenarios** | `scenario.completed` | Emitted upon running what-if scenario analyses. |
| **Optimization** | `optimization.completed` | Emitted upon completing budget-constrained portfolio optimization. |
| **Recommendations** | `recommendation.generated` | Emitted when actionable remediation items are prioritized. |
| **Ingestion** | `dataset.ingested` | Emitted following validated CSV / integration pipeline runs. |
| **Diagnostics** | `ping` | Diagnostic event dispatched for webhook verification. |

Subscribers support wildcard filters (e.g., `["*"]` or `["asset.*"]`).

### 2.4 Reliable Outbox Queue & Retry Backoff
- Emitting an event (`emit_event`) writes a record to `webhook_events` and stages corresponding `webhook_deliveries` entries.
- HTTP POST deliveries record request headers, serialized body, response status codes, latency duration in milliseconds, and error details.
- On delivery failure, the outbox schedules automatic retries using exponential backoff:
  $$\text{backoff\_seconds} = 2^{\text{attempt}} \times 5$$
  (5s, 10s, 20s, 40s, 80s) up to the configured `retry_limit` (default 5).

---

## 3. Database Schema

### 3.1 `webhooks` Table
- `id` (INTEGER, PK, Autoincrement)
- `webhook_id` (VARCHAR(100), Unique, Indexed, e.g., `WHK-XXXXX`)
- `tenant_id` (VARCHAR(100), Indexed, Default: `"default"`)
- `name` (VARCHAR(150), Not Null)
- `target_url` (VARCHAR(1000), Not Null)
- `secret` (VARCHAR(255), Not Null)
- `events` (TEXT, Not Null, JSON list)
- `is_active` (BOOLEAN, Indexed, Default: `True`)
- `retry_limit` (INTEGER, Default: 5)
- `timeout_seconds` (INTEGER, Default: 10)
- `created_by` (VARCHAR(100), Nullable)
- `created_at` (DATETIME, UTC)
- `updated_at` (DATETIME, UTC)
- `last_triggered_at` (DATETIME, Nullable)
- `failure_count` (INTEGER, Default: 0)

### 3.2 `webhook_events` Table
- `id` (INTEGER, PK, Autoincrement)
- `event_id` (VARCHAR(100), Unique, Indexed, e.g., `EVT-XXXXX`)
- `tenant_id` (VARCHAR(100), Indexed)
- `event_type` (VARCHAR(100), Indexed)
- `payload` (TEXT, Not Null, JSON)
- `occurred_at` (DATETIME, Indexed, UTC)
- `status` (VARCHAR(30), Indexed, Default: `"pending"`)
- `created_at` (DATETIME, UTC)

### 3.3 `webhook_deliveries` Table
- `id` (INTEGER, PK, Autoincrement)
- `delivery_id` (VARCHAR(100), Unique, Indexed, e.g., `DEL-XXXXX`)
- `webhook_id` (VARCHAR(100), Indexed)
- `event_id` (VARCHAR(100), Indexed)
- `tenant_id` (VARCHAR(100), Indexed)
- `target_url` (VARCHAR(1000), Not Null)
- `event_type` (VARCHAR(100), Not Null)
- `request_headers` (TEXT, Nullable, JSON)
- `request_body` (TEXT, Nullable, JSON)
- `response_status_code` (INTEGER, Nullable)
- `response_body` (TEXT, Nullable)
- `status` (VARCHAR(30), Indexed, `pending` | `success` | `failed` | `retrying`)
- `attempt_count` (INTEGER, Default: 0)
- `max_attempts` (INTEGER, Default: 5)
- `next_attempt_at` (DATETIME, Indexed, Nullable)
- `last_error` (TEXT, Nullable)
- `duration_ms` (FLOAT, Default: 0.0)
- `created_at` (DATETIME, Indexed, UTC)
- `delivered_at` (DATETIME, Nullable)

---

## 4. API Endpoints

| Method | Endpoint | Description | Authorization |
|---|---|---|---|
| `POST` | `/api/v1/webhooks` | Register new webhook (returns plaintext secret once) | `require_permission(webhooks:manage)` |
| `GET` | `/api/v1/webhooks` | List webhooks for current tenant (masked secrets) | `require_permission(webhooks:read)` |
| `GET` | `/api/v1/webhooks/{webhook_id}` | Inspect webhook details (masked secret) | `require_permission(webhooks:read)` |
| `PUT` | `/api/v1/webhooks/{webhook_id}` | Update URL, subscribed events, active state, or limits | `require_permission(webhooks:manage)` |
| `DELETE` | `/api/v1/webhooks/{webhook_id}` | Delete webhook subscription and deliveries | `require_permission(webhooks:manage)` |
| `POST` | `/api/v1/webhooks/{webhook_id}/test` | Trigger test ping event to verify endpoint | `require_permission(webhooks:manage)` |
| `GET` | `/api/v1/webhooks/{webhook_id}/deliveries` | View delivery attempts for a specific webhook | `require_permission(webhooks:read)` |
| `GET` | `/api/v1/webhooks/deliveries` | View all delivery logs for the tenant | `require_permission(webhooks:read)` |
| `POST` | `/api/v1/webhooks/deliveries/{delivery_id}/retry` | Manually re-trigger a failed delivery attempt | `require_permission(webhooks:manage)` |

---

## 5. Verification & Test Evidence

Test Suite: `backend/tests/unit/test_fr36_webhooks.py`  
Total Tests: **10** | Passed: **10** | Failed: **0**

- `test_webhook_url_validation_valid`: Verified public HTTPS endpoint acceptance.
- `test_webhook_url_validation_invalid_scheme`: Verified FTP and file URI schemes rejected.
- `test_webhook_url_validation_metadata_blocked`: Verified cloud metadata `169.254.169.254` blocked.
- `test_webhook_url_validation_local_blocked`: Verified private IP address ranges blocked.
- `test_secret_masking`: Verified confidential secret masking (`whsec_0123****4567`).
- `test_hmac_signature_generation_and_verification`: Verified HMAC-SHA256 calculations and replay protection window.
- `test_webhook_creation_and_secret_revelation`: Verified single-time raw secret return and secure database storage.
- `test_event_matching_logic`: Verified exact, namespace wildcard (`asset.*`), and global wildcard (`*`) routing.
- `test_event_emission_creates_deliveries`: Verified emission queues deliveries into the outbox.
- `test_api_webhook_lifecycle_and_test_ping`: Verified registration, secret hiding on read, test ping emission, delivery inspection, and deletion.

