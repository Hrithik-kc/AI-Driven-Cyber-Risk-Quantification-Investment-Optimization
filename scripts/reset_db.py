"""Reset the database to an empty schema with 0 hardcoded rows (ready for custom synthetic upload)."""

import sys
import os
from pathlib import Path

# Add repository root to sys.path so 'backend...' can be imported from any working directory
_repo_root = Path(__file__).resolve().parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.app.database import engine, Base, init_db

# Drop all tables and recreate clean schema
Base.metadata.drop_all(bind=engine)
init_db()

print("Database reset successfully: All hardcoded records removed. Schema is clean and ready for synthetic data upload.")
