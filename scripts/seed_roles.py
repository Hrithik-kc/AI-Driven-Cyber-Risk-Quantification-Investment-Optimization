"""Seed all 5 enterprise roles into cyber_risk.db."""
from backend.app.database import SessionLocal, init_db
from backend.app.models import UserRecord, TenantRecord, TenantMembershipRecord
from backend.app.core.rbac import RoleEnum
from backend.app.core.security import hash_password

init_db()
db = SessionLocal()

default_tenant = db.query(TenantRecord).filter(TenantRecord.slug == "default").first()

users_to_ensure = [
    ("admin@cyberrisk.local", "AdminPass123!", "Super Administrator", RoleEnum.SUPER_ADMIN.value, True),
    ("orgadmin@cyberrisk.local", "AdminPass123!", "Organization Administrator", RoleEnum.ADMIN.value, False),
    ("analyst@cyberrisk.local", "AnalystPass123!", "Security Analyst User", RoleEnum.SECURITY_ANALYST.value, False),
    ("riskmanager@cyberrisk.local", "RiskPass123!", "Risk Manager User", RoleEnum.RISK_MANAGER.value, False),
    ("executive@cyberrisk.local", "ExecPass123!", "Executive Viewer User", RoleEnum.VIEWER.value, False),
]

for email, pwd, name, role, is_super in users_to_ensure:
    u = db.query(UserRecord).filter(UserRecord.email == email).first()
    if not u:
        u = UserRecord(
            user_id=f"USR-{role.upper()[:4]}-001",
            email=email,
            hashed_password=hash_password(pwd),
            full_name=name,
            role=role,
            is_active=True,
            is_superuser=is_super,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    if default_tenant and role != RoleEnum.SUPER_ADMIN.value:
        m = db.query(TenantMembershipRecord).filter(
            TenantMembershipRecord.tenant_id == default_tenant.tenant_id,
            TenantMembershipRecord.user_id == u.user_id,
        ).first()
        if not m:
            m = TenantMembershipRecord(
                membership_id=f"MEM-{role.upper()[:4]}-001",
                tenant_id=default_tenant.tenant_id,
                user_id=u.user_id,
                tenant_role=role,
                is_active=True,
            )
            db.add(m)
            db.commit()

print("Users in DB:", [(u.email, u.role, u.is_active, u.is_superuser) for u in db.query(UserRecord).all()])
db.close()
