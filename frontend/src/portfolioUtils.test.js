/**
 * Portfolio financial utility tests.
 *
 * Verifies exact decimal conversion, monetary formatting,
 * asset allocation and invalid financial inputs.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  toUnits,
  formatMoney,
  calculateAllocation,
} from "./portfolioUtils.js";


// Verify eight-decimal financial precision.
test("converts decimal values without precision loss", () => {
  assert.equal(
    toUnits("0.12345678"),
    12345678n
  );

  assert.equal(
    toUnits("10000.00000001"),
    1000000000001n
  );
});


// Verify monetary formatting.
test("formats wallet balance as USD", () => {
  assert.equal(
    formatMoney("10000.00000000"),
    "$10,000.00"
  );
});


// Verify monetary rounding.
test("rounds financial amounts to cents", () => {
  assert.equal(
    formatMoney("10.12500000"),
    "$10.13"
  );

  assert.equal(
    formatMoney("9999.99500000"),
    "$10,000.00"
  );
});


// Reject unsupported financial values.
test("rejects invalid financial amounts", () => {
  for (const value of [
    "-100",
    "NaN",
    "Infinity",
    "0.123456789",
    "",
  ]) {
    assert.throws(() => toUnits(value));
  }
});


// Verify newly registered account allocation.
test("new account contains 100 percent cash", () => {
  const result = calculateAllocation({
    cash_balance: "10000.00000000",
    holdings: [],
  });

  assert.equal(result[0].percentage, 100);
  assert.equal(result[1].percentage, 0);
  assert.equal(result[2].percentage, 0);
});


// Verify diversified portfolio allocation.
test("calculates stock and cryptocurrency allocation", () => {
  const result = calculateAllocation({
    cash_balance: "4000.00000000",
    holdings: [
      {
        asset_type: "STOCK",
        cost_basis: "3500.00000000",
      },
      {
        asset_type: "CRYPTO",
        cost_basis: "2500.00000000",
      },
    ],
  });

  assert.deepEqual(
    result.map(item => item.percentage),
    [40, 35, 25]
  );
});


// Prevent division by zero for empty portfolios.
test("handles an empty portfolio safely", () => {
  const result = calculateAllocation({
    cash_balance: "0",
    holdings: [],
  });

  assert.ok(
    result.every(item => item.percentage === 0)
  );
});