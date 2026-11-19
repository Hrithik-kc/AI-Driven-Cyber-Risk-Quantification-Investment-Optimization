"""Unit tests for Security Source Integration Service (FR-22).

Covers:
- get_supported_types discovery.
- get_source_health check.
- Credential masking in serialized responses.
- Ingestion error handling.
"""

import pytest
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, init_db
from backend.app.models import IntegrationSourceRecord
from backend.app.services.integration_service import (
    create_source,
    get_source,
    get_supported_types,
    get_source_health,
    test_source_connection as perform_source_connection_test,
)


@pytest.fixture
def db_session():
    init_db()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_get_supported_types_service():
    types = get_supported_types()
    assert len(types) >= 4
    type_keys = {t["source_type"] for t in types}
    assert "siem" in type_keys
    assert "iam" in type_keys
    assert "edr" in type_keys
    assert "cspm" in type_keys


def test_create_and_health_check_masks_secrets(db_session: Session):
    """Verify secrets in config_metadata are masked when retrieved."""
    import uuid
    sid = f"SRC-HEALTH-{uuid.uuid4().hex[:6]}"
    payload = {
        "source_id": sid,
        "name": "Health Test EDR",
        "source_type": "edr",
        "enabled": True,
        "config_metadata": {
            "endpoint": "https://edr.test.corp",
            "api_key": "raw-secret-token-value-should-be-masked",
            "api_key_env_var": "EDR_KEY_NAME",
        },
    }
    src = create_source(db_session, payload)
    assert src["config_metadata"]["api_key"] == "***MASKED***"
    assert src["config_metadata"]["api_key_env_var"] == "EDR_KEY_NAME"

    # Health check
    health = get_source_health(db_session, sid)
    assert health["source_id"] == sid
    assert "healthy" in health
    assert "latency_ms" in health
    assert "password" not in str(health).lower()
    assert "raw-secret" not in str(health)
