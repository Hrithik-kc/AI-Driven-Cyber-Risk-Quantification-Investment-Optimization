import { describe, it } from "node:test";
import assert from "node:assert/strict";

describe("Frontend API Contracts & Query Builders", () => {
  it("serializes asset filter query parameters accurately", () => {
    const filters = {
      page: 2,
      page_size: 50,
      asset_type: "database",
      criticality: "Critical",
      internet_exposed: true,
      service_id: "SVC-PAYMENTS",
      sort_by: "asset_value_inr",
      sort_order: "desc" as const,
    };

    const params = new URLSearchParams();
    if (filters.page) params.set("page", filters.page.toString());
    if (filters.page_size) params.set("page_size", filters.page_size.toString());
    if (filters.asset_type) params.set("asset_type", filters.asset_type);
    if (filters.criticality) params.set("criticality", filters.criticality);
    if (filters.internet_exposed !== undefined) {
      params.set("internet_exposed", filters.internet_exposed ? "true" : "false");
    }
    if (filters.service_id) params.set("service_id", filters.service_id);
    if (filters.sort_by) params.set("sort_by", filters.sort_by);
    if (filters.sort_order) params.set("sort_order", filters.sort_order);

    const qs = params.toString();
    assert.equal(
      qs,
      "page=2&page_size=50&asset_type=database&criticality=Critical&internet_exposed=true&service_id=SVC-PAYMENTS&sort_by=asset_value_inr&sort_order=desc"
    );
  });

  it("handles empty or default query parameters gracefully", () => {
    const params = new URLSearchParams();
    const query = params.toString() ? `?${params.toString()}` : "";
    assert.equal(query, "");
  });

  it("encodes asset and vulnerability IDs safely for URI paths", () => {
    const rawAssetId = "AST/FIN#01 2026";
    const encoded = encodeURIComponent(rawAssetId);
    assert.equal(encoded, "AST%2FFIN%2301%202026");
  });
});
