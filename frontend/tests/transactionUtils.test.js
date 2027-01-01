import test from "node:test";
import assert from "node:assert/strict";

import {
  formatDecimal,
  formatTransactionAmount,
  buildTransactionCsv,
} from "../src/transactionUtils.js";

test("preserves decimal precision", () => {
  assert.equal(
    formatDecimal("0.12345678"),
    "0.12345678"
  );
});

test("formats signed cash movements", () => {
  assert.equal(
    formatTransactionAmount("-134.85000000"),
    "−$134.85"
  );

  assert.equal(
    formatTransactionAmount("10000"),
    "+$10,000.00"
  );
});

test("handles missing transaction values", () => {
  assert.equal(formatDecimal(null), "—");
});

test("exports transaction records", () => {

  const csv = buildTransactionCsv([
    {
      transaction_id: "test-id",
      transaction_type: "BUY",
      symbol: "NVDA",
      asset_name: "NVIDIA Corporation",
      quantity: "1",
      unit_price: "134.85",
      total_amount: "134.85",
      cash_delta: "-134.85",
      currency: "USD",
      created_at: "2027-01-01T10:00:00Z",
    },
  ]);

  assert.ok(csv.includes("Transaction ID"));
  assert.ok(csv.includes('"NVDA"'));
  assert.ok(csv.includes("-134.85"));
});

test("protects CSV against spreadsheet formulas", () => {

  const csv = buildTransactionCsv([
    {
      asset_name: "=1+1",
    },
  ]);

  assert.ok(csv.includes("\"'=1+1\""));
});