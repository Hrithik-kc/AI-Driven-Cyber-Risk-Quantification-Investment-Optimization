import { describe, it } from "node:test";
import assert from "node:assert";
import { getRoleDestination } from "../src/lib/api/auth.ts";

describe("Authentication & RBAC Routing Matrix", () => {
  it("routes super_admin to Super Admin Portal", () => {
    assert.strictEqual(getRoleDestination("super_admin"), "/admin/super");
  });

  it("routes admin to Organization Admin Portal", () => {
    assert.strictEqual(getRoleDestination("admin"), "/admin/org");
  });

  it("routes security_analyst to Vulnerabilities Technical Dashboard", () => {
    assert.strictEqual(getRoleDestination("security_analyst"), "/vulnerabilities");
  });

  it("routes risk_manager to Risk Analysis Quantification Dashboard", () => {
    assert.strictEqual(getRoleDestination("risk_manager"), "/risk-analysis");
  });

  it("routes executive viewer to Overview Executive Dashboard", () => {
    assert.strictEqual(getRoleDestination("viewer"), "/overview");
  });

  it("falls back to overview for unrecognized roles", () => {
    assert.strictEqual(getRoleDestination("unknown_role"), "/overview");
  });
});
