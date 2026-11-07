# Spec: 02-source-adapters (FR-22)

## Feature: Security Source Integration Framework (FR-22)

### 1. Requirements
- **FR-22.1**: Common Adapter Interface defining a standardized lifecycle:
  - Configuration & validation (`validate_config`)
  - Connection & authentication testing (`test_connection`)
  - Data collection (`fetch_data`)
  - Data normalization (`normalize_data`)
  - Error handling & status reporting (`SourceStatus`)
- **FR-22.2**: Support core source categories:
  - SIEM (e.g., Wazuh, Splunk, Elastic)
  - IAM (e.g., Okta, Entra ID, Keycloak)
  - EDR (e.g., CrowdStrike Falcon, SentinelOne, Defender)
  - CSPM (e.g., AWS Security Hub, Wiz, Prisma Cloud)
  - Asset Inventory & CMDB, Threat Intel, CSV
- **FR-22.3**: Standardized internal format via `NormalizedSecurityRecord`:
  - `event_id`, `source_id`, `source_type`, `event_type`, `severity`, `title`, `description`, `entity_type`, `entity_id`, `attributes`, `data_label`, `is_mock`.
- **FR-22.4**: Credential & Secret Protection:
  - Sensitive configuration keys (`api_key`, `token`, `secret`, `password`, `auth_token`, etc.) are masked (`***MASKED***`) in API outputs and logs.
  - Secret values read securely from environment variables via `get_credential()`.
- **FR-22.5**: Mock / Sample Adapters:
  - Concrete sample implementations (`SiemSampleAdapter`, `IamSampleAdapter`, `EdrSampleAdapter`, `CspmSampleAdapter`) labeled with `data_label: "simulated"` and `is_mock: True`.
  - Live vs. simulated telemetry clearly demarcated.

### 2. Architecture & Modules
- `backend/app/adapters/base.py`: Abstract `SourceAdapter`, `SourceType`, `SourceStatus`, `NormalizedSecurityRecord`, and `mask_secret_dict`.
- `backend/app/adapters/registry.py`: Dynamic registry (`register_adapter`, `create_adapter`, `get_supported_source_types`).
- `backend/app/adapters/siem_sample.py`: SIEM telemetry adapter.
- `backend/app/adapters/iam_sample.py`: IAM privileged access & MFA adapter.
- `backend/app/adapters/edr_sample.py`: EDR endpoint detection & CVE adapter.
- `backend/app/adapters/cspm_sample.py`: CSPM cloud misconfiguration adapter.
- `backend/app/services/integration_service.py`: Service orchestration for source registration, validation, health metrics, and secret filtering.
- `backend/app/api/routes/sources.py`: REST endpoints:
  - `GET /api/integrations/sources/types`: Supported integration types catalog.
  - `GET /api/integrations/sources`: List configured sources.
  - `POST /api/integrations/sources`: Register new source.
  - `GET /api/integrations/sources/{id}`: Retrieve source (secrets masked).
  - `PUT /api/integrations/sources/{id}`: Update source config.
  - `DELETE /api/integrations/sources/{id}`: Delete source.
  - `POST /api/integrations/sources/{id}/validate`: Validate connectivity & config.
  - `GET /api/integrations/sources/{id}/health`: Query latency, heartbeat, and health.

### 3. Acceptance Tests & Evidence
- Unit tests: `backend/tests/unit/adapters/test_security_adapters.py` (8/8 passed).
- Service tests: `backend/tests/unit/services/test_integration_service_ext.py` (2/2 passed).
- API tests: `backend/tests/api/test_sources_framework_api.py` (5/5 passed).
- Full pipeline integration: `backend/tests/e2e/test_fr21_fr22_fr23_pipeline.py` (passed).
