/**
 * Portfolio financial utilities.
 * Preserve monetary precision using fixed-point BigInt arithmetic.
 */

// Convert a decimal string into eight-decimal fixed-point units.
export function toUnits(value) {
  const text = String(value);

  if (!/^\d+(\.\d{1,8})?$/.test(text)) {
    throw new Error("Invalid financial amount.");
  }

  const [whole, fraction = ""] = text.split(".");

  return (
    BigInt(whole) * 100000000n +
    BigInt(fraction.padEnd(8, "0"))
  );
}

// Display monetary values rounded to two decimal places.
export function formatMoney(value) {
  const units = toUnits(value);

  const cents = (units + 500000n) / 1000000n;

  const whole = cents / 100n;

  const fraction = String(cents % 100n)
    .padStart(2, "0");

  return `$${whole.toLocaleString("en-US")}.${fraction}`;
}

// Calculate portfolio allocation using invested acquisition cost.
export function calculateAllocation(portfolio) {
  const cash = toUnits(portfolio.cash_balance);

  let stocks = 0n;
  let crypto = 0n;
  let other = 0n;

  for (const holding of portfolio.holdings) {
    const cost = toUnits(holding.cost_basis);

    if (holding.asset_type === "STOCK") {
      stocks += cost;
    } else if (holding.asset_type === "CRYPTO") {
      crypto += cost;
    } else {
      other += cost;
    }
  }

  const total = cash + stocks + crypto + other;

  const categories = [
    {
      name: "Available cash",
      amount: cash,
      color: "#d9b568",
    },
    {
      name: "Stocks",
      amount: stocks,
      color: "#60a5fa",
    },
    {
      name: "Cryptocurrency",
      amount: crypto,
      color: "#a78bfa",
    },
  ];

  if (other > 0n) {
    categories.push({
      name: "Other assets",
      amount: other,
      color: "#34d399",
    });
  }

  return categories.map(category => ({
    ...category,

    // Convert only the bounded percentage to Number
    // for chart rendering.
    percentage: total === 0n
      ? 0
      : Number(category.amount * 10000n / total) / 100,
  }));
}