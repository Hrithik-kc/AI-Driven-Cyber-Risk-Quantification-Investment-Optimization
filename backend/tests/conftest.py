"""Shared pytest fixtures."""

import sys
from pathlib import Path

# Ensure repository root is on sys.path so 'backend.app...' imports resolve in tests
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.app.database import init_db

# Ensure all database tables exist before tests execute
init_db()
