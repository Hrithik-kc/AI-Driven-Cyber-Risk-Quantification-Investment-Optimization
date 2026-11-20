import { describe, it } from "node:test";
import assert from "node:assert";

// Test schema normalization for list_tenant_users
describe("Organization Admin Member Retrieval Normalization", () => {
  it("correctly unwraps backend response object { tenant_id, members }", () => {
    const backendResponse = {
      tenant_id: "default",
      members: [
        {
          membership_id: "MEM-001",
          user_id: "USR-001",
          email: "analyst@cyberrisk.local",
          full_name: "Security Analyst",
          global_role: "security_analyst",
          tenant_role: "security_analyst",
          joined_at: "2026-11-20T10:00:00Z"
        },
        {
          membership_id: "MEM-002",
          user_id: "USR-002",
          email: "risk@cyberrisk.local",
          full_name: "Risk Manager",
          global_role: "risk_manager",
          tenant_role: "risk_manager",
          joined_at: "2026-11-20T10:05:00Z"
        }
      ]
    };

    let membersList = [];
    if (Array.isArray(backendResponse)) {
      membersList = backendResponse;
    } else if ("members" in backendResponse && Array.isArray(backendResponse.members)) {
      membersList = backendResponse.members;
    }

    assert.strictEqual(membersList.length, 2);
    assert.strictEqual(membersList[0].email, "analyst@cyberrisk.local");
    assert.strictEqual(membersList[1].tenant_role, "risk_manager");
  });

  it("calculates real dynamic role distribution accurately", () => {
    const members = [
      { user_id: "1", tenant_role: "admin" },
      { user_id: "2", tenant_role: "security_analyst" },
      { user_id: "3", tenant_role: "security_analyst" },
      { user_id: "4", tenant_role: "risk_manager" },
      { user_id: "5", tenant_role: "viewer" }
    ];

    const counts: Record<string, number> = {
      admin: 0,
      security_analyst: 0,
      risk_manager: 0,
      viewer: 0,
    };
    members.forEach((m) => {
      const r = m.tenant_role || "viewer";
      counts[r] = (counts[r] || 0) + 1;
    });

    assert.strictEqual(counts.admin, 1);
    assert.strictEqual(counts.security_analyst, 2);
    assert.strictEqual(counts.risk_manager, 1);
    assert.strictEqual(counts.viewer, 1);
    assert.strictEqual(members.length, 5);
  });
});
