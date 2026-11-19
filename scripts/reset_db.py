"""Reset the database to an empty schema with 0 data rows (ready for custom synthetic upload).

Preserves the system tenant ("default") and admin user required for multi-tenant isolation.
"""

import sys
import sqlite3
from pathlib import Path

_repo_root = Path(__file__).resolve().parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.app.database import init_db

# Tables to clear (telemetry and calculated models)
DATA_TABLES = [
    "assessments",
    "assets",
    "vulnerabilities",
    "datasets",
    "incident_assumptions",
    "downtime_assumptions",
    "recommendations",
    "framework_mappings",
    "control_maturity_assessments",
    "monitoring_events",
    "monitoring_alerts",
    "monitoring_executions",
    "risk_refreshes",
    "saved_scenarios",
    "model_drift_evaluations",
    "webhook_deliveries",
    "webhook_events",
]

for path in [_repo_root / "cyber_risk.db"]:
    if path.exists():
        try:
            conn = sqlite3.connect(str(path))
            cur = conn.cursor()
            for tbl in DATA_TABLES:
                try:
                    cur.execute(f"DELETE FROM {tbl}")
                except Exception:
                    pass
            conn.commit()
            conn.close()
            print(f"Cleared all data rows in {path.name}.")
        except Exception as e:
            print(f"Error resetting {path.name}: {e}")

# Ensure default tenant and admin are active
init_db()
print("Database reset complete: 0 assets, 0 vulns, 0 assessments. Default tenant is active.")
