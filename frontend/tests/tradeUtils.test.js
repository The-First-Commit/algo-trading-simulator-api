import test from "node:test";
import assert from "node:assert/strict";

import {
  parseTradeAmount,
  calculateOrderTotal,
  getOrderPreview,
} from "../src/tradeUtils.js";


test("calculates whole quantity trade amount", () => {

  assert.equal(
    calculateOrderTotal("2", "100"),
    "200.00000000"
  );

});


test("preserves fractional trading precision", () => {

  assert.equal(
    calculateOrderTotal("0.12345678", "2"),
    "0.24691356"
  );

});


test("rounds trade amount using half-up rounding", () => {

  assert.equal(
    calculateOrderTotal("0.00000001", "0.5"),
    "0.00000001"
  );

});


test("rejects unsupported financial values", () => {

  for (const value of [
    "0",
    "-1",
    "1e2",
    "NaN",
    "0.123456789",
    "10000000000000000",
    1.25,
  ]) {
    assert.throws(() => parseTradeAmount(value));
  }

});


test("rejects trade amount rounded to zero", () => {

  assert.throws(() =>
    calculateOrderTotal("0.00000001", "0.1")
  );

});


test("rejects overflowing trade amount", () => {

  assert.throws(() =>
    calculateOrderTotal(
      "9999999999999999.99999999",
      "2"
    )
  );

});


test("calculates BUY order preview", () => {

  const preview = getOrderPreview({
    side: "BUY",
    quantity: "2",
    unitPrice: "100",
    cashBalance: "10000",
    ownedQuantity: "0",
  });

  assert.deepEqual(preview, {
    totalAmount: "200.00000000",
    cashAfterTrade: "9800.00000000",
    quantityAfterTrade: "2.00000000",
  });

});


test("calculates SELL order preview", () => {

  const preview = getOrderPreview({
    side: "SELL",
    quantity: "1",
    unitPrice: "100",
    cashBalance: "9800",
    ownedQuantity: "2",
  });

  assert.deepEqual(preview, {
    totalAmount: "100.00000000",
    cashAfterTrade: "9900.00000000",
    quantityAfterTrade: "1.00000000",
  });

});


test("prevents overspending in BUY preview", () => {

  assert.throws(() =>
    getOrderPreview({
      side: "BUY",
      quantity: "101",
      unitPrice: "100",
      cashBalance: "10000",
      ownedQuantity: "0",
    })
  );

});


test("prevents overselling in SELL preview", () => {

  assert.throws(() =>
    getOrderPreview({
      side: "SELL",
      quantity: "3",
      unitPrice: "100",
      cashBalance: "9800",
      ownedQuantity: "2",
    })
  );

});