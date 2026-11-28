import sys
from pathlib import Path
from datetime import datetime, timezone

repo_root = Path.cwd()
sys.path.insert(0, str(repo_root))

from backend.app.database import SessionLocal
from backend.app.models import Assessment

db = SessionLocal()
if db.query(Assessment).count() == 0:
    ass = Assessment(
        timestamp=datetime.now(timezone.utc),
        lef=0.35,
        lm_mean=2500000.0,
        lm_std=1.2,
        eal=1773745.07,
        var_95=8770384.32,
        cvar_95=19117734.86,
        tenant_id="default",
        trigger_reason="Initial Baseline Seed",
        is_latest=True,
    )
    db.add(ass)
    db.commit()
    print("Seeded baseline assessment successfully.")
else:
    print(f"Assessments already exist: {db.query(Assessment).count()} records.")
db.close()
