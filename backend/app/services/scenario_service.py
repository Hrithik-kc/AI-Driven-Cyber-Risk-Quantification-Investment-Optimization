"""
Scenario service — orchestrates DB + engine for what-if scenarios and stress testing.
"""

from __future__ import annotations

from backend.app.services.stress_testing_service import execute_stress_tests

__all__ = ["execute_stress_tests"]
