import sys
from pathlib import Path

_repo_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_repo_root))

from backend.app.database import SessionLocal
from backend.app.services.governance_service import (
    sync_tenant_framework,
    get_governance_summary,
    list_framework_mappings,
    get_governance_coverage,
    get_governance_gaps,
)
from backend.app.models import Control, FrameworkMappingRecord

def main():
    db = SessionLocal()
    try:
        tenant_id = "default"
        print("--- BEFORE SYNC ---")
        ctrls_before = db.query(Control).filter(Control.tenant_id == tenant_id).count()
        maps_before = db.query(FrameworkMappingRecord).filter(FrameworkMappingRecord.tenant_id == tenant_id).count()
        print(f"Tenant '{tenant_id}': controls={ctrls_before}, mappings={maps_before}")

        print("\n--- RUNNING SYNC ---")
        res = sync_tenant_framework(db, tenant_id=tenant_id)
        print("Sync result status:", res.get("sync_status"))
        print("Controls synced:", res.get("controls_synced"))
        print("Mappings synced:", res.get("mappings_synced"))

        print("\n--- AFTER SYNC SUMMARY ---")
        summary = get_governance_summary(db, tenant_id=tenant_id)
        print("Overall coverage:", summary.get("overall_coverage_pct"), "%")
        print("Total active mappings:", summary.get("total_active_mappings"))
        print("Total gaps identified:", summary.get("total_gaps_identified"))
        print("Functions overview:")
        for fid, fmeta in summary.get("functions_overview", {}).items():
            print(f"  {fid} ({fmeta.get('name')}): {fmeta.get('coverage_pct')}% ({fmeta.get('covered_outcomes')}/{fmeta.get('total_outcomes')})")

        print("\n--- ISOLATION CHECK: TNT-ISOLATED-TEST ---")
        iso_maps = list_framework_mappings(db, tenant_id="TNT-ISOLATED-TEST")
        print("Isolated tenant mappings count:", len(iso_maps))
        assert len(iso_maps) == 0, "Tenant isolation failure! Isolated tenant should have 0 mappings."
        print("Tenant isolation test PASSED!")

    finally:
        db.close()

if __name__ == "__main__":
    main()
