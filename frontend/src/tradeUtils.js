/**
 * Trade.Uzee financial calculation utilities.
 *
 * Uses fixed-point BigInt arithmetic to avoid
 * floating-point errors in order previews.
 */

import { toUnits } from "./portfolioUtils.js";

const SCALE = 100000000n;

const MAX_UNITS = 999999999999999999999999n;


export function parseTradeAmount(
  value,
  allowZero = false
) {
  if (
    typeof value !== "string" ||
    !/^[0-9]{1,16}(\.[0-9]{1,8})?$/.test(value)
  ) {
    throw new Error("Invalid amount or decimal precision.");
  }

  const units = toUnits(value);

  if (units > MAX_UNITS) {
    throw new Error("Amount exceeds the supported limit.");
  }

  if (!allowZero && units === 0n) {
    throw new Error("Amount must be greater than zero.");
  }

  return units;
}


export function unitsToDecimal(units) {
  if (
    typeof units !== "bigint" ||
    units < 0n ||
    units > MAX_UNITS
  ) {
    throw new Error("Invalid financial amount.");
  }

  const whole = units / SCALE;

  const fraction = String(
    units % SCALE
  ).padStart(8, "0");

  return `${whole}.${fraction}`;
}


export function calculateOrderTotal(quantity, unitPrice) {

  const quantityUnits = parseTradeAmount(quantity);

  const priceUnits = parseTradeAmount(unitPrice);

  // Round half up to eight decimal places.
  const total = (
    quantityUnits * priceUnits + SCALE / 2n
  ) / SCALE;

  if (total === 0n) {
    throw new Error(
      "Order amount is below the supported precision."
    );
  }

  if (total > MAX_UNITS) {
    throw new Error(
      "Order amount exceeds the supported limit."
    );
  }

  return unitsToDecimal(total);
}


export function getOrderPreview({
  side,
  quantity,
  unitPrice,
  cashBalance,
  ownedQuantity,
}) {

  if (side !== "BUY" && side !== "SELL") {
    throw new Error("Invalid order side.");
  }

  const amount = calculateOrderTotal(
    quantity,
    unitPrice
  );

  const total = parseTradeAmount(amount);

  const quantityUnits = parseTradeAmount(quantity);

  const cash = parseTradeAmount(cashBalance, true);

  const owned = parseTradeAmount(ownedQuantity, true);

  let remainingCash;
  let remainingQuantity;

  if (side === "BUY") {

    if (total > cash) {
      throw new Error("Insufficient wallet balance.");
    }

    remainingCash = cash - total;

    remainingQuantity = owned + quantityUnits;

  } else {

    if (quantityUnits > owned) {
      throw new Error("Insufficient asset quantity.");
    }

    remainingCash = cash + total;

    remainingQuantity = owned - quantityUnits;
  }

  return {
    totalAmount: amount,

    cashAfterTrade: unitsToDecimal(
      remainingCash
    ),

    quantityAfterTrade: unitsToDecimal(
      remainingQuantity
    ),
  };
}