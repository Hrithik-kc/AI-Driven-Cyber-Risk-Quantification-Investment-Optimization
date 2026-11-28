import sqlite3

con = sqlite3.connect("cyber_risk.db")
cur = con.cursor()
print("--- TENANTS ---")
for r in cur.execute("SELECT tenant_id, name, slug FROM tenants").fetchall():
    print(r)

print("\n--- MEMBERSHIPS ---")
for r in cur.execute("SELECT membership_id, tenant_id, user_id, tenant_role FROM tenant_memberships").fetchall():
    print(r)

print("\n--- USERS ---")
for r in cur.execute("SELECT user_id, email, role, is_active FROM users").fetchall():
    print(r)
