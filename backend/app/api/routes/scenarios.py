"""
Routes for scenarios and stress testing. Keep thin: parse -> service -> return.
"""

from __future__ import annotations

from backend.app.api.routes.stress_tests import router

__all__ = ["router"]
