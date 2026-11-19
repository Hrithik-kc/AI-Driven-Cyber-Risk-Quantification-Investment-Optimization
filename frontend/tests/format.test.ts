import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { formatINR, formatPercent, formatNumber, formatDate, formatShortDate } from "../src/lib/format.ts";

describe("Format Utilities", () => {
  it("formats INR currency values with Indian comma grouping", () => {
    assert.match(formatINR(100000), /1,00,000/);
    assert.match(formatINR(5000000), /50,00,000/);
    assert.equal(formatINR(0), "₹0");
    assert.equal(formatINR(null), "₹0");
    assert.equal(formatINR(undefined), "₹0");
  });

  it("formats percentages with specified decimals", () => {
    assert.equal(formatPercent(45.678, 1), "45.7%");
    assert.equal(formatPercent(100, 0), "100%");
    assert.equal(formatPercent(0), "0.0%");
    assert.equal(formatPercent(null), "0.0%");
  });

  it("formats integers with en-IN numbering", () => {
    assert.equal(formatNumber(1000), "1,000");
    assert.equal(formatNumber(100000), "1,00,000");
    assert.equal(formatNumber(null), "0");
  });

  it("safely formats valid and invalid dates", () => {
    assert.equal(formatDate(null), "N/A");
    assert.equal(formatDate(""), "N/A");
    const valid = formatDate("2026-10-26T10:00:00Z");
    assert.ok(valid.length > 0 && valid !== "N/A");
  });
});
