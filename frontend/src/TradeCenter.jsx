import { useEffect, useRef, useState } from "react";

import {
  ArrowLeftRight,
  TrendingUp,
  RefreshCw,
  Wallet,
  CheckCircle2,
  ShieldCheck,
} from "lucide-react";

import {
  getMarketAssets,
  getMarketQuote,
  getPortfolio,
  submitTrade,
} from "./api";

import { formatMoney } from "./portfolioUtils";

import { getOrderPreview } from "./tradeUtils";

import "./trade.css";


export default function TradeCenter({ token, userId }) {

  const storageKey = `tradeuzee:pending-order:${userId}`;

  const [assets, setAssets] = useState([]);
  const [assetId, setAssetId] = useState("");

  const [portfolio, setPortfolio] = useState(null);
  const [quote, setQuote] = useState(null);

  const [side, setSide] = useState("BUY");
  const [quantity, setQuantity] = useState("1");

  const [assetError, setAssetError] = useState("");
  const [portfolioError, setPortfolioError] = useState("");
  const [quoteError, setQuoteError] = useState("");
  const [orderError, setOrderError] = useState("");
  const [notice, setNotice] = useState("");

  const [quoteLoading, setQuoteLoading] = useState(false);

  const [quoteVersion, setQuoteVersion] = useState(0);
  const [portfolioVersion, setPortfolioVersion] = useState(0);

  const [review, setReview] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const submitLock = useRef(false);

  const [pending, setPending] = useState(() => {
    try {
      return JSON.parse(
        sessionStorage.getItem(storageKey) || "null"
      );
    } catch {
      return null;
    }
  });

  const selectedAsset = assets.find(
    asset => asset.id === assetId
  );

  const holding = portfolio?.holdings.find(
    item => item.asset_id === assetId
  );

  const ownedQuantity = holding?.quantity || "0";


  // Load supported market assets.
  useEffect(() => {

    let active = true;

    getMarketAssets(token, { limit: 100 })
      .then(data => {
        if (active) setAssets(data);
      })
      .catch(error => {
        if (active) setAssetError(error.message);
      });

    return () => {
      active = false;
    };

  }, [token]);


  // Retrieve the current authenticated portfolio.
  useEffect(() => {

    let active = true;

    setPortfolio(null);
    setPortfolioError("");

    getPortfolio(token)
      .then(data => {
        if (active) setPortfolio(data);
      })
      .catch(error => {
        if (active) setPortfolioError(error.message);
      });

    return () => {
      active = false;
    };

  }, [token, portfolioVersion]);


  // Fetch prices only for the selected asset.
  useEffect(() => {

    setQuote(null);
    setQuoteError("");

    if (!assetId) return;

    let active = true;

    setQuoteLoading(true);

    getMarketQuote(token, assetId)
      .then(data => {
        if (active) setQuote(data);
      })
      .catch(error => {
        if (active) setQuoteError(error.message);
      })
      .finally(() => {
        if (active) setQuoteLoading(false);
      });

    return () => {
      active = false;
    };

  }, [token, assetId, quoteVersion]);


  const validQuote = (
    quote &&
    quote.asset_id === assetId &&
    ["PROVIDER", "CACHED"].includes(quote.cache_status) &&
    quote.currency === "USD"
  );

  let preview = null;
  let previewError = "";

  if (portfolio && validQuote && quantity) {

    try {

      preview = getOrderPreview({
        side,
        quantity,
        unitPrice: quote.price,
        cashBalance: portfolio.cash_balance,
        ownedQuantity,
      });

    } catch (error) {

      previewError = error.message;
    }
  }


  function resetReview() {
    setReview(null);
    setReceipt(null);
    setOrderError("");
    setNotice("");
  }


  function reviewOrder(event) {

    event.preventDefault();

    if (
      !preview ||
      !validQuote ||
      quoteLoading ||
      pending ||
      submitting
    ) return;

    setOrderError("");
    setNotice("");
    setReceipt(null);

    setReview({
      symbol: selectedAsset.symbol,
      preview,
      body: {
        asset_id: assetId,
        client_order_id: crypto.randomUUID(),
        side,
        quantity,
        expected_unit_price: quote.price,
        expected_market_date: quote.market_date,
      },
    });
  }


  function clearPending() {

    sessionStorage.removeItem(storageKey);
    setPending(null);
  }


  async function confirmOrder(order) {

    if (!order || submitLock.current) return;

    submitLock.current = true;
    setSubmitting(true);
    setOrderError("");
    setNotice("");

    const isRetry = Boolean(pending);

    try {

      // Persist the original order ID before sending.
      // Retrying must reuse the same ID.
      sessionStorage.setItem(
        storageKey,
        JSON.stringify(order)
      );

    } catch {

      setOrderError(
        "Unable to save the order reference. No order was sent."
      );

      submitLock.current = false;
      setSubmitting(false);
      return;
    }

    setPending(order);
    setReview(null);

    try {

      const result = await submitTrade(
        token,
        order.body
      );

      clearPending();

      setReceipt(result);
      setQuantity("1");

      // Reload committed wallet and holding values.
      setPortfolioVersion(value => value + 1);

    } catch (error) {

      const duplicate = (
        error.status === 409 &&
        error.message.toLowerCase().includes(
          "already been executed"
        )
      );

      if (duplicate) {

        clearPending();

        setNotice(
          "The server confirmed that this order was already executed. Your portfolio has been refreshed."
        );

        setPortfolioVersion(value => value + 1);

      } else if (
        !isRetry &&
        [400, 401, 403, 404, 409, 422].includes(
          error.status
        )
      ) {

        // A definite rejection on the initial request.
        clearPending();

        setOrderError(error.message);

      } else {

        // A connection/server error may leave the outcome unknown.
        // Keep the original order ID for a safe retry.
        setOrderError(
          `${error.message} Order outcome is not confirmed. Retry the same order rather than creating a new one.`
        );

      }

    } finally {

      submitLock.current = false;
      setSubmitting(false);
    }
  }


  const controlsDisabled = (
    submitting || Boolean(pending) || Boolean(review)
  );


  return (
    <div className="trade-page">

      <section className="trade-banner">

        <div>
          <h2>Make your next move.</h2>

          <p>
            Practice stock and cryptocurrency trading
            using virtual funds and real-world reference prices.
          </p>
        </div>

        <ArrowLeftRight size={44} />

      </section>


      <div className="trade-metrics">

        <section className="uzee-panel trade-stat">
          <Wallet size={21} />
          <span>Available cash</span>

          <strong>
            {portfolio
              ? formatMoney(portfolio.cash_balance)
              : "—"}
          </strong>
        </section>

        <section className="uzee-panel trade-stat">
          <TrendingUp size={21} />
          <span>Available assets</span>
          <strong>{assets.length}</strong>
        </section>

        <section className="uzee-panel trade-stat">
          <ShieldCheck size={21} />
          <span>Trading mode</span>
          <strong>Virtual</strong>
        </section>

      </div>


      {portfolioError && (
        <section className="uzee-panel" role="alert">

          {portfolioError}

          <button
            className="trade-secondary"
            onClick={() =>
              setPortfolioVersion(value => value + 1)
            }
          >
            Reload portfolio
          </button>

        </section>
      )}


      <div className="trade-layout">

        <section className="uzee-panel trade-ticket">

          <h2>Order ticket</h2>

          <form onSubmit={reviewOrder}>

            <label htmlFor="trade-asset">
              Market asset
            </label>

            <select
              id="trade-asset"
              value={assetId}
              disabled={controlsDisabled}
              onChange={event => {
                resetReview();
                setQuote(null);
                setAssetId(event.target.value);
              }}
            >
              <option value="">
                Select stock or cryptocurrency
              </option>

              {assets.map(asset => (
                <option
                  key={asset.id}
                  value={asset.id}
                >
                  {asset.symbol} — {asset.name}
                </option>
              ))}

            </select>

            {assetError && (
              <p className="trade-error" role="alert">
                {assetError}
              </p>
            )}


            <div className="trade-side">

              {["BUY", "SELL"].map(value => (
                <button
                  key={value}
                  type="button"
                  disabled={controlsDisabled}
                  aria-pressed={side === value}
                  className={
                    side === value
                      ? `active ${value.toLowerCase()}`
                      : ""
                  }
                  onClick={() => {
                    resetReview();
                    setSide(value);
                  }}
                >
                  {value === "BUY" ? "Buy" : "Sell"}
                </button>
              ))}

            </div>


            <label htmlFor="trade-quantity">
              Quantity
            </label>

            <input
              id="trade-quantity"
              inputMode="decimal"
              value={quantity}
              disabled={controlsDisabled}
              onChange={event => {
                resetReview();
                setQuantity(event.target.value);
              }}
              placeholder="0.00000000"
              required
            />

            <small>
              Supports up to 8 decimal places.
            </small>


            <dl className="trade-summary">

              <div>
                <dt>Owned quantity</dt>
                <dd>{portfolio ? ownedQuantity : "—"}</dd>
              </div>

              <div>
                <dt>Reference price</dt>
                <dd>{validQuote ? `$${quote.price}` : "—"}</dd>
              </div>

              <div>
                <dt>Estimated order value</dt>
                <dd>
                  {preview
                    ? `$${preview.totalAmount}`
                    : "—"}
                </dd>
              </div>

              <div>
                <dt>Cash after trade</dt>
                <dd>
                  {preview
                    ? formatMoney(preview.cashAfterTrade)
                    : "—"}
                </dd>
              </div>

            </dl>


            {previewError && (
              <p className="trade-error" role="alert">
                {previewError}
              </p>
            )}

            <button
              className={`trade-primary ${side.toLowerCase()}`}
              disabled={
                !preview ||
                !validQuote ||
                quoteLoading ||
                controlsDisabled
              }
              type="submit"
            >
              Review {side === "BUY" ? "buy" : "sell"} order
            </button>

          </form>

        </section>


        <section className="uzee-panel trade-market">

          <div className="trade-heading">

            <h2>Market information</h2>

            <button
              className="trade-secondary"
              disabled={
                !assetId ||
                quoteLoading ||
                controlsDisabled
              }
              onClick={() => {
                resetReview();
                setQuoteVersion(value => value + 1);
              }}
            >
              <RefreshCw size={15} />
              Refresh
            </button>

          </div>


          {!selectedAsset ? (

            <div className="trade-empty">
              <TrendingUp size={44} />
              <h3>Select an asset</h3>
              <p>Choose an asset to retrieve its reference price.</p>
            </div>

          ) : (

            <>
              <p>{selectedAsset.name}</p>

              <h3 className="trade-symbol">
                {selectedAsset.symbol}
              </h3>

              <p>{selectedAsset.exchange}</p>

              {quoteLoading && (
                <p role="status">Loading market price...</p>
              )}

              {quoteError && (
                <p className="trade-error" role="alert">
                  {quoteError}
                </p>
              )}

              {quote && quote.asset_id === assetId && (

                <>
                  <strong className="trade-price">
                    ${quote.price}
                  </strong>

                  <dl className="trade-summary">

                    <div>
                      <dt>Price source</dt>
                      <dd>{quote.provider}</dd>
                    </div>

                    <div>
                      <dt>Market date</dt>
                      <dd>{quote.market_date}</dd>
                    </div>

                    <div>
                      <dt>Data type</dt>
                      <dd>
                        {quote.data_type === "END_OF_DAY"
                          ? "End-of-day"
                          : "Exchange rate"}
                      </dd>
                    </div>

                    <div>
                      <dt>Quote status</dt>
                      <dd>{quote.cache_status}</dd>
                    </div>

                  </dl>

                  {quote.cache_status === "STALE" && (
                    <p className="trade-error">
                      This quote cannot be used for trading.
                    </p>
                  )}

                  <p>
                    Reference prices may be delayed.
                    Final execution is validated by the server.
                  </p>

                </>
              )}

            </>
          )}

        </section>

      </div>


      {review && (

        <section className="uzee-panel trade-confirmation">

          <h2>Confirm your order</h2>

          <h3>{review.body.side} {review.symbol}</h3>

          <dl className="trade-summary">

            <div>
              <dt>Quantity</dt>
              <dd>{review.body.quantity}</dd>
            </div>

            <div>
              <dt>Confirmed reference price</dt>
              <dd>${review.body.expected_unit_price}</dd>
            </div>

            <div>
              <dt>Estimated total</dt>
              <dd>${review.preview.totalAmount}</dd>
            </div>

          </dl>

          <p>
            This order uses virtual funds only.
          </p>

          <div className="trade-actions">

            <button
              className="trade-secondary"
              onClick={() => setReview(null)}
            >
              Cancel
            </button>

            <button
              className={`trade-primary ${review.body.side.toLowerCase()}`}
              disabled={submitting}
              onClick={() => confirmOrder(review)}
            >
              Confirm order
            </button>

          </div>

        </section>
      )}


      {pending && (

        <section className="uzee-panel trade-confirmation">

          <h2>Pending order confirmation</h2>

          <p>
            {pending.body.side} {pending.symbol} —
            Quantity: {pending.body.quantity}
          </p>

          <p>
            {submitting
              ? "Submitting your virtual order..."
              : "Retry this original order to avoid duplicate execution."}
          </p>

          <button
            className="trade-secondary"
            disabled={submitting}
            onClick={() => confirmOrder(pending)}
          >
            {submitting ? "Processing..." : "Retry same order"}
          </button>

        </section>
      )}


      {orderError && (
        <p className="trade-error trade-message" role="alert">
          {orderError}
        </p>
      )}

      {notice && (
        <p className="trade-message" role="status">
          {notice}
        </p>
      )}


      {receipt && (

        <section className="uzee-panel trade-receipt" role="status">

          <CheckCircle2 size={32} />

          <h2>Trade executed successfully</h2>

          <p>
            {receipt.side} · {receipt.symbol}
          </p>

          <dl className="trade-summary">

            <div>
              <dt>Executed quantity</dt>
              <dd>{receipt.quantity}</dd>
            </div>

            <div>
              <dt>Execution price</dt>
              <dd>${receipt.unit_price}</dd>
            </div>

            <div>
              <dt>Total amount</dt>
              <dd>${receipt.total_amount}</dd>
            </div>

            <div>
              <dt>Remaining cash</dt>
              <dd>{formatMoney(receipt.cash_balance)}</dd>
            </div>

            <div>
              <dt>Current holding</dt>
              <dd>{receipt.holding_quantity}</dd>
            </div>

            <div>
              <dt>Executed at</dt>
              <dd>
                {new Date(receipt.created_at).toLocaleString()}
              </dd>
            </div>

            <div>
              <dt>Transaction ID</dt>
              <dd className="trade-reference">
                {receipt.transaction_id}
              </dd>
            </div>

          </dl>

        </section>
      )}

    </div>
  );
}