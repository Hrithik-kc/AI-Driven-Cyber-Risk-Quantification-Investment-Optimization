import sys
from pathlib import Path

repo_root = Path.cwd()
sys.path.insert(0, str(repo_root))

from backend.app.database import SessionLocal
from backend.app.services.ingestion_service import reset_platform_data
from backend.app.models import AssetRecord, VulnerabilityRecord, UserRecord, TenantRecord

db = SessionLocal()
u_before = db.query(UserRecord).count()
t_before = db.query(TenantRecord).count()
print(f"Initial state: assets={db.query(AssetRecord).count()}, users={u_before}, tenants={t_before}")

# Test 1: Clean reset to 0
res_clean = reset_platform_data(db=db, preserve_controls=True, reseed_sample_data=False)
print(f"Clean reset: assets={db.query(AssetRecord).count()}, vulns={db.query(VulnerabilityRecord).count()}")
assert db.query(AssetRecord).count() == 0, "Assets not cleared"
assert db.query(VulnerabilityRecord).count() == 0, "Vulns not cleared"
assert db.query(UserRecord).count() == u_before, "Users should be preserved"
assert db.query(TenantRecord).count() == t_before, "Tenants should be preserved"

# Test 2: Reseed sample bundle
res_sample = reset_platform_data(db=db, preserve_controls=True, reseed_sample_data=True)
print(f"Sample reseed: assets={db.query(AssetRecord).count()}, vulns={db.query(VulnerabilityRecord).count()}")
assert db.query(AssetRecord).count() > 0, "Assets not reseeded"
assert db.query(VulnerabilityRecord).count() > 0, "Vulns not reseeded"
assert db.query(UserRecord).count() == u_before, "Users should be preserved"

print("TEST COMPLETED SUCCESSFULLY: 100% PASS")
db.close()
