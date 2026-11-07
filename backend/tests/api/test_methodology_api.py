"""API integration tests for Methodology Documentation (FR-20).

Covers:
- GET /api/methodology
- GET /api/methodology/{section}
- Section aliases and 404 error handling.
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_list_methodology_sections():
    """Verify listing all documented methodology sections."""
    resp = client.get("/api/methodology")
    assert resp.status_code == 200
    data = resp.json()
    assert "sections" in data
    assert len(data["sections"]) >= 3
    keys = [s["section_key"] for s in data["sections"]]
    assert "formulas" in keys
    assert "assumptions" in keys
    assert "limitations" in keys


def test_get_formulas_section():
    """Verify formulas section contains core risk equations."""
    resp = client.get("/api/methodology/formulas")
    assert resp.status_code == 200
    data = resp.json()
    assert data["section_key"] == "formulas"
    assert "content_markdown" in data
    md = data["content_markdown"]
    assert "Poisson" in md
    assert "Lognormal" in md
    assert "EAL" in md
    assert "ROSI" in md


def test_get_assumptions_section():
    """Verify assumptions section content."""
    resp = client.get("/api/methodology/assumptions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["section_key"] == "assumptions"
    assert "content_markdown" in data
    md = data["content_markdown"]
    assert "Statistical" in md or "Poisson" in md


def test_get_limitations_section():
    """Verify limitations and disclaimers section content."""
    resp = client.get("/api/methodology/limitations")
    assert resp.status_code == 200
    data = resp.json()
    assert data["section_key"] == "limitations"
    assert "content_markdown" in data
    md = data["content_markdown"]
    assert "compliance" in md.lower() or "disclaimer" in md.lower()


def test_get_alias_section():
    """Verify aliases such as 'simulation' map to formulas."""
    resp = client.get("/api/methodology/simulation")
    assert resp.status_code == 200
    data = resp.json()
    assert data["section_key"] == "formulas"


def test_get_unknown_section_404():
    """Unknown sections return 404 with list of valid sections."""
    resp = client.get("/api/methodology/nonexistent_section_xyz")
    assert resp.status_code == 404
    assert "Valid sections" in resp.json()["detail"]

