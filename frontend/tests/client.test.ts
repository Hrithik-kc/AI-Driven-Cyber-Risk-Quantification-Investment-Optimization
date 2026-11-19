import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { ApiClientError } from "../src/lib/api/client.ts";

describe("API Client Error Handling", () => {
  it("properly initializes ApiClientError with code and details", () => {
    const err = new ApiClientError({
      code: "NOT_FOUND",
      message: "Asset AST-999 not found",
      details: { entity: "asset", id: "AST-999" },
      status: 404,
    });

    assert.equal(err.name, "ApiClientError");
    assert.equal(err.code, "NOT_FOUND");
    assert.equal(err.message, "Asset AST-999 not found");
    assert.equal(err.status, 404);
    assert.deepEqual(err.details, { entity: "asset", id: "AST-999" });
  });

  it("handles timeout abort error payload", () => {
    const err = new ApiClientError({
      code: "TIMEOUT",
      message: "Request timed out after 15000ms",
    });

    assert.equal(err.code, "TIMEOUT");
    assert.match(err.message, /timed out/);
  });
});
