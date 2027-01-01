import { useEffect, useState } from "react";

import {
  Receipt,
  RefreshCw,
  Download,
  Copy,
  ArrowDownLeft,
  ArrowUpRight,
  Wallet,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import { getTransactions } from "./api";

import {
  formatDecimal,
  formatTransactionAmount,
  buildTransactionCsv,
} from "./transactionUtils";

import "./transactions.css";


const PAGE_SIZE = 20;

const filters = [
  ["", "All transactions"],
  ["BUY", "Buy"],
  ["SELL", "Sell"],
  ["INITIAL_CREDIT", "Initial credit"],
];


function formatDate(value) {

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Unavailable"
    : date.toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "medium",
      });
}


export default function TransactionHistory({ token }) {

  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);

  const [result, setResult] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const items = result?.items || [];


  useEffect(() => {

    let active = true;

    setLoading(true);
    setResult(null);
    setError("");
    setMessage("");

    getTransactions(token, {
      transactionType: filter,
      limit: PAGE_SIZE,
      offset,
    })
      .then(data => {
        if (active) setResult(data);
      })
      .catch(error => {
        if (active) setError(error.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };

  }, [token, filter, offset, reload]);


  function changeFilter(value) {

  if (value === filter && offset === 0) return;

  setResult(null);
  setLoading(true);
  setFilter(value);
  setOffset(0);
}

  function refresh() {

    setResult(null);
    setLoading(true);
    setOffset(0);
    setReload(value => value + 1);
  }


  async function copyTransactionId(id) {

    try {

      await navigator.clipboard.writeText(id);

      setMessage("Transaction ID copied.");

    } catch {

      setMessage(
        "Unable to copy the transaction ID."
      );
    }
  }


  function exportCsv() {

    if (!items.length) return;

    const csv = buildTransactionCsv(items);

    const blob = new Blob(
      ["\uFEFF", csv],
      { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;

    link.download = (
      `Trade-Uzee-transactions-${new Date()
        .toISOString()
        .slice(0, 10)}.csv`
    );

    document.body.appendChild(link);

    link.click();
    link.remove();

    setTimeout(
      () => URL.revokeObjectURL(url),
      1000
    );

    setMessage(
      "Displayed transaction page exported."
    );
  }


  return (
    <div className="transactions-page">

      <section className="transaction-banner">

        <div>

          <h2>Your trading activity.</h2>

          <p>
            Review virtual purchases, sales and wallet
            credits recorded in the financial ledger.
          </p>

        </div>

        <Receipt size={48} />

      </section>


      <section className="uzee-panel">

        <div className="transaction-toolbar">

          <h2>Transaction history</h2>

          <div className="transaction-actions">

            <button
              className="transaction-button"
              disabled={loading}
              onClick={refresh}
            >
              <RefreshCw size={16} />
              Refresh
            </button>

            <button
              className="transaction-button"
              disabled={loading || !items.length}
              onClick={exportCsv}
            >
              <Download size={16} />
              Export page CSV
            </button>

          </div>

        </div>


        <div className="transaction-filters">

          {filters.map(([value, label]) => (

            <button
              key={label}
              aria-pressed={filter === value}
              className={
                filter === value ? "active" : ""
              }
              onClick={() => changeFilter(value)}
              disabled={loading}
            >
              {label}
            </button>

          ))}

        </div>


        {message && (
          <p role="status">{message}</p>
        )}


        {loading ? (

          <p role="status">
            Loading transaction history...
          </p>

        ) : error ? (

          <p className="transaction-error" role="alert">
            {error}
          </p>

        ) : items.length === 0 ? (

          <div className="transaction-empty">

            <Receipt size={42} />

            <h3>No transactions found</h3>

            <p>
              No records match the selected filter.
            </p>

          </div>

        ) : (

          <div className="uzee-table-wrap">

            <table className="transaction-table">

              <thead>

                <tr>
                  <th>Transaction</th>
                  <th>Type</th>
                  <th>Quantity</th>
                  <th>Execution price</th>
                  <th>Cash movement</th>
                  <th>Date & time</th>
                  <th>Reference</th>
                </tr>

              </thead>

              <tbody>

                {items.map(transaction => {

                  const isBuy =
                    transaction.transaction_type === "BUY";

                  const isCredit =
                    transaction.transaction_type ===
                    "INITIAL_CREDIT";

                  const Icon = isCredit
                    ? Wallet
                    : isBuy
                      ? ArrowDownLeft
                      : ArrowUpRight;

                  return (

                    <tr key={transaction.transaction_id}>

                      <td>

                        <div className="transaction-asset">

                          <span
                            className={
                              `transaction-icon ${
                                isBuy ? "negative" : "positive"
                              }`
                            }
                          >
                            <Icon size={20} />
                          </span>

                          <div>

                            <strong>
                              {transaction.symbol ||
                                "Initial funding"}
                            </strong>

                            <small>
                              {transaction.asset_name ||
                                "Virtual wallet"}
                            </small>

                          </div>

                        </div>

                      </td>

                      <td>

                        <span
                          className={`transaction-tag ${
                            isBuy ? "negative" : "positive"
                          }`}
                        >
                          {isCredit
                            ? "CREDIT"
                            : transaction.transaction_type}
                        </span>

                      </td>

                      <td>
                        {formatDecimal(transaction.quantity)}
                      </td>

                      <td>
                        {transaction.unit_price === null
                          ? "—"
                          : `$${formatDecimal(
                              transaction.unit_price,
                              2
                            )}`}
                      </td>

                      <td
                        className={`transaction-amount ${
                          isBuy ? "negative" : "positive"
                        }`}
                      >
                        {formatTransactionAmount(
                          transaction.cash_delta
                        )}
                      </td>

                      <td>
                        {formatDate(
                          transaction.created_at
                        )}
                      </td>

                      <td>

                        <button
                          className="transaction-button"
                          title={transaction.transaction_id}
                          aria-label={
                            `Copy transaction ID ${
                              transaction.transaction_id
                            }`
                          }
                          onClick={() =>
                            copyTransactionId(
                              transaction.transaction_id
                            )
                          }
                        >
                          <Copy size={14} />

                          {transaction.transaction_id.slice(
                            0,
                            8
                          )}…

                        </button>

                      </td>

                    </tr>
                  );
                })}

              </tbody>

            </table>

          </div>

        )}


        <div className="transaction-pagination">

          <span>

            {items.length
              ? `Showing ${offset + 1}–${
                  offset + items.length
                }`
              : "No records displayed"}

          </span>

          <div className="transaction-actions">

            <button
              className="transaction-button"
              disabled={loading || offset === 0}
              onClick={() =>
                setOffset(value =>
                  Math.max(0, value - PAGE_SIZE)
                )
              }
            >
              <ChevronLeft size={16} />
              Previous
            </button>

            <button
              className="transaction-button"
              disabled={
                loading || !result?.has_more
              }
              onClick={() =>
                setOffset(value => value + PAGE_SIZE)
              }
            >
              Next
              <ChevronRight size={16} />
            </button>

          </div>

        </div>

      </section>

    </div>
  );
}