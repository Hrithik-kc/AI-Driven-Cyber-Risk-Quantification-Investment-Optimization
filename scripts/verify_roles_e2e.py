"""Test and verify all 5 enterprise roles credentials and JWT issuance."""
import sys
from pathlib import Path

# Ensure root on path
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from backend.app.database import SessionLocal
from backend.app.core.security import verify_password, create_access_token, decode_access_token
from backend.app.models import UserRecord

db = SessionLocal()

roles_data = [
    ("admin@cyberrisk.local", "AdminPass123!", "super_admin"),
    ("orgadmin@cyberrisk.local", "AdminPass123!", "admin"),
    ("analyst@cyberrisk.local", "AnalystPass123!", "security_analyst"),
    ("riskmanager@cyberrisk.local", "RiskPass123!", "risk_manager"),
    ("executive@cyberrisk.local", "ExecPass123!", "viewer"),
]

for email, pwd, expected_role in roles_data:
    user = db.query(UserRecord).filter(UserRecord.email == email).first()
    assert user is not None, f"Missing user: {email}"
    assert verify_password(pwd, user.hashed_password), f"Invalid password for {email}"
    assert user.role == expected_role, f"Role mismatch for {email}"
    assert user.is_active is True, f"User inactive: {email}"

    # Verify JWT creation & decoding
    token = create_access_token({"sub": user.user_id, "role": user.role, "email": user.email})
    decoded = decode_access_token(token)
    assert decoded["sub"] == user.user_id
    assert decoded["role"] == expected_role
    assert decoded["email"] == email

    print(f"[VERIFIED] {email:30} Role: {user.role:18} Token JTI: {decoded['jti'][:8]}... OK")

db.close()
print("\nALL 5 ENTERPRISE ROLES VERIFIED SUCCESSFULLY!")
