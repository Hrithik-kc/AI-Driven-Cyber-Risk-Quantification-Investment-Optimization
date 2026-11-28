"""Verification script for Organization Admin user provisioning, tenant isolation, and member retrieval."""

import sys
from pathlib import Path

# Add project root to path
_repo_root = Path(__file__).resolve().parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.app.database import get_db, SessionLocal
from backend.app.models import UserRecord, TenantRecord, TenantMembershipRecord
from backend.app.services import user_service, tenant_service

def run_tests():
    db = SessionLocal()
    print("=" * 60)
    print("ORGANIZATION ADMIN PROVISIONING & TENANT ISOLATION TESTS")
    print("=" * 60)

    try:
        # TEST 1: Retrieve members of tenant 'default'
        default_members = tenant_service.get_tenant_users(db, tenant_id="default")
        print(f"\n[TEST 1] Tenant 'default' members count: {len(default_members)}")
        for m in default_members:
            print(f"  - User: {m['email']} | Tenant Role: {m['tenant_role']}")
        assert len(default_members) > 0, "Default tenant should have members"
        print("  -> TEST 1 PASSED: Successfully retrieved members for default tenant.")

        # TEST 2: Add a new member to tenant 'default'
        test_email = "test.analyst.new@cyberrisk.local"
        existing = user_service.get_user_by_email(db, test_email)
        if existing:
            # Clean up previous test run
            db.query(TenantMembershipRecord).filter(TenantMembershipRecord.user_id == existing.user_id).delete()
            db.delete(existing)
            db.commit()

        new_user = user_service.create_user(
            db,
            email=test_email,
            password="Password123!",
            full_name="New Test Analyst",
            role="security_analyst",
            tenant_id="default",
        )
        print(f"\n[TEST 2] Created new user: {new_user.email} (ID: {new_user.user_id})")

        # Verify membership association
        membership = db.query(TenantMembershipRecord).filter(
            TenantMembershipRecord.tenant_id == "default",
            TenantMembershipRecord.user_id == new_user.user_id
        ).first()
        assert membership is not None, "Tenant membership record must exist in database"
        assert membership.tenant_role == "security_analyst", "Tenant role must match"
        print(f"  - Confirmed TenantMembershipRecord: {membership.membership_id} (Tenant: {membership.tenant_id})")

        # Refetch member list to verify immediate presence
        refetched = tenant_service.get_tenant_users(db, tenant_id="default")
        user_ids = [m["user_id"] for m in refetched]
        assert new_user.user_id in user_ids, "Newly created user must appear in get_tenant_users"
        print(f"  -> TEST 2 PASSED: Member verified in tenant member list (Total: {len(refetched)}).")

        # TEST 3: Tenant Isolation Check
        wipro_tenant = db.query(TenantRecord).filter(TenantRecord.slug == "wipro").first()
        if not wipro_tenant:
            wipro_tenant = tenant_service.create_tenant(db, name="WIPRO Corp", slug="wipro")
        
        wipro_members = tenant_service.get_tenant_users(db, tenant_id=wipro_tenant.tenant_id)
        wipro_user_ids = [m["user_id"] for m in wipro_members]
        assert new_user.user_id not in wipro_user_ids, "User created in 'default' must NOT appear in 'wipro' tenant!"
        print(f"\n[TEST 3] Tenant Isolation Verified:")
        print(f"  - Tenant '{wipro_tenant.name}' ({wipro_tenant.tenant_id}) members: {len(wipro_members)}")
        print(f"  - User '{new_user.email}' is strictly isolated and absent from 'wipro'.")
        print("  -> TEST 3 PASSED: Zero cross-tenant leakage.")

        # TEST 4: Duplicate Email Validation
        print("\n[TEST 4] Testing Duplicate Email Handling:")
        try:
            user_service.create_user(
                db,
                email=test_email,
                password="AnotherPassword!",
                full_name="Duplicate Attempt",
                role="viewer",
                tenant_id="default",
            )
            assert False, "Should have thrown ValueError for duplicate email"
        except ValueError as e:
            print(f"  - Expected validation error caught: {e}")
            print("  -> TEST 4 PASSED: Duplicate email correctly blocked.")

        print("\n" + "=" * 60)
        print("ALL VERIFICATION TESTS COMPLETED SUCCESSFULLY!")
        print("=" * 60)

    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
