/**
 * Transaction display and CSV export utilities.
 */


export function formatDecimal(value, minimumDecimals = 0) {

  if (value === null || value === undefined) {
    return "—";
  }

  const raw = String(value);

  if (!/^-?\d+(\.\d+)?$/.test(raw)) {
    return "—";
  }

  const negative = raw.startsWith("-");

  const unsigned = negative
    ? raw.slice(1)
    : raw;

  const [whole, fraction = ""] = unsigned.split(".");

  const grouped = whole.replace(
    /\B(?=(\d{3})+(?!\d))/g,
    ","
  );

  const decimals = fraction
    .replace(/0+$/, "")
    .padEnd(minimumDecimals, "0");

  return (
    `${negative ? "-" : ""}${grouped}` +
    `${decimals ? "." + decimals : ""}`
  );
}


export function formatTransactionAmount(value) {

  const raw = String(value);

  if (raw.startsWith("-")) {

    return `−$${formatDecimal(raw.slice(1), 2)}`;
  }

  return `+$${formatDecimal(raw, 2)}`;
}


// Protect text cells from spreadsheet formula injection.
function csvText(value) {

  let text = String(value ?? "");

  if (/^[\s\uFEFF]*[=+\-@]/.test(text)) {
    text = "'" + text;
  }

  return `"${text.replace(/"/g, '""')}"`;
}


function csvNumber(value) {

  const raw = String(value ?? "");

  return /^-?\d+(\.\d+)?$/.test(raw)
    ? raw
    : "";
}


export function buildTransactionCsv(transactions) {

  const headers = [
    "Transaction ID",
    "Transaction Type",
    "Symbol",
    "Asset Name",
    "Quantity",
    "Unit Price",
    "Total Amount",
    "Cash Delta",
    "Currency",
    "Timestamp UTC",
  ];

  const rows = transactions.map(transaction => [

    csvText(transaction.transaction_id),
    csvText(transaction.transaction_type),
    csvText(transaction.symbol),
    csvText(transaction.asset_name),

    csvNumber(transaction.quantity),
    csvNumber(transaction.unit_price),
    csvNumber(transaction.total_amount),
    csvNumber(transaction.cash_delta),

    csvText(transaction.currency),
    csvText(transaction.created_at),

  ].join(","));

  return [
    headers.join(","),
    ...rows,
  ].join("\r\n");
}