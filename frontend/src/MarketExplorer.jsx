import { useEffect, useState } from "react";

import {
  Search,
  TrendingUp,
  Bitcoin,
  RefreshCw,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import {
  getMarketAssets,
  getMarketQuote,
} from "./api";

import "./market.css";

const PAGE_SIZE = 20;

const categories = [
  ["", "All assets"],
  ["STOCK", "Stocks"],
  ["CRYPTO", "Cryptocurrency"],
];


// Preserve decimal prices without converting to float.
function formatPrice(value, currency) {
  const raw = String(value);

  if (!/^\d+(\.\d+)?$/.test(raw)) {
    return `${raw} ${currency}`;
  }

  const [whole, fraction = ""] = raw.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const decimals = fraction.replace(/0+$/, "").padEnd(2, "0");

  return `${currency === "USD" ? "$" : currency + " "}${grouped}.${decimals}`;
}


function formatTimestamp(value) {
  if (!value) return "Not provided";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Unavailable"
    : date.toLocaleString("en-US", {
        timeZone: "UTC",
        timeZoneName: "short",
      });
}


export default function MarketExplorer({ token }) {
  const [assets, setAssets] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [offset, setOffset] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);

  const [selection, setSelection] = useState(null);
  const [quote, setQuote] = useState(null);
  const [quoteLoading, setQuoteLoading] = useState(false);
  const [quoteError, setQuoteError] = useState("");

  const selected = selection?.asset;


  // Fetch the searchable asset catalog.
  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");

    const timer = setTimeout(async () => {
      try {
        const result = await getMarketAssets(token, {
          search,
          assetType: category,
          limit: PAGE_SIZE,
          offset,
        });

        if (active) {
          setAssets(result);
        }
      } catch (error) {
        if (active) {
          setAssets([]);
          setError(error.message);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }, 250);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [token, search, category, offset, reload]);


  // Request prices only when the user selects an asset.
  useEffect(() => {
    if (!selection) return;

    let active = true;

    setQuote(null);
    setQuoteError("");
    setQuoteLoading(true);

    getMarketQuote(token, selection.asset.id)
      .then(result => {
        if (active) setQuote(result);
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
  }, [token, selection]);


  function selectAsset(asset) {
    setQuote(null);
    setQuoteError("");
    setQuoteLoading(true);
    setSelection({ asset });
  }


  function changeCategory(value) {
    setCategory(value);
    setOffset(0);
  }


  return (
    <div className="market-page">

      <section className="market-banner">
        <div>
          <span className="market-eyebrow">
            TRADE.UZEE MARKETS
          </span>

          <h2>Discover your next opportunity.</h2>

          <p>
            Explore stocks and digital assets using
            real-world reference prices in a virtual
            trading environment.
          </p>
        </div>

        <TrendingUp size={58} aria-hidden="true" />
      </section>


      <div className="market-layout">

        <section className="uzee-panel market-catalog">

          <div className="market-heading">
            <h2>Explore markets</h2>

            <button
              className="market-button"
              onClick={() => setReload(value => value + 1)}
              disabled={loading}
            >
              <RefreshCw size={15} />
              Refresh
            </button>
          </div>


          <div className="market-search">
            <Search size={19} />

            <input
              aria-label="Search market assets"
              placeholder="Search by name or symbol..."
              maxLength={150}
              value={search}
              onChange={event => {
                setSearch(event.target.value);
                setOffset(0);
              }}
            />
          </div>


          <div className="market-filters">
            {categories.map(([value, label]) => (
              <button
                key={label}
                aria-pressed={category === value}
                className={category === value ? "active" : ""}
                onClick={() => changeCategory(value)}
              >
                {label}
              </button>
            ))}
          </div>


          {loading ? (
            <p role="status">Loading market assets...</p>
          ) : error ? (
            <p className="market-error" role="alert">
              {error}
            </p>
          ) : assets.length === 0 ? (
            <p>No matching assets found.</p>
          ) : (
            <div className="uzee-table-wrap">
              <table className="market-table">

                <thead>
                  <tr>
                    <th>Asset</th>
                    <th>Category</th>
                    <th>Exchange</th>
                    <th>Quote</th>
                  </tr>
                </thead>

                <tbody>
                  {assets.map(asset => {
                    const Icon = asset.asset_type === "CRYPTO"
                      ? Bitcoin
                      : TrendingUp;

                    return (
                      <tr
                        key={asset.id}
                        className={
                          selected?.id === asset.id
                            ? "market-selected-row"
                            : ""
                        }
                      >
                        <td>
                          <div className="market-asset">

                            <span className={`market-icon ${asset.asset_type.toLowerCase()}`}>
                              <Icon size={20} />
                            </span>

                            <div>
                              <strong>{asset.symbol}</strong>
                              <small>{asset.name}</small>
                            </div>

                          </div>
                        </td>

                        <td>
                          <span className={`market-category ${asset.asset_type.toLowerCase()}`}>
                            {asset.asset_type}
                          </span>
                        </td>

                        <td>{asset.exchange}</td>

                        <td>
                          <button
                            className="market-quote-button"
                            onClick={() => selectAsset(asset)}
                            disabled={
                              quoteLoading &&
                              selected?.id === asset.id
                            }
                          >
                            View price
                            <ArrowUpRight size={14} />
                          </button>
                        </td>

                      </tr>
                    );
                  })}
                </tbody>

              </table>
            </div>
          )}


          <div className="market-pagination">

            <button
              className="market-button"
              disabled={loading || offset === 0}
              onClick={() => setOffset(value =>
                Math.max(0, value - PAGE_SIZE)
              )}
            >
              <ChevronLeft size={16} />
              Previous
            </button>

            <button
              className="market-button"
              disabled={loading || !!error || assets.length < PAGE_SIZE}
              onClick={() => setOffset(value =>
                value + PAGE_SIZE
              )}
            >
              Next
              <ChevronRight size={16} />
            </button>

          </div>

        </section>


        <section className="uzee-panel market-details">

          <h2>Asset details</h2>

          {!selected ? (
            <div className="market-empty">
              <TrendingUp size={42} />
              <h3>Select an asset</h3>
              <p>
                Choose a stock or cryptocurrency to
                view its latest available price.
              </p>
            </div>
          ) : (
            <>
              <div className="market-selected-asset">
                <span>{selected.name}</span>
                <h2>{selected.symbol}</h2>
                <p>{selected.exchange}</p>
              </div>

              {quoteLoading ? (
                <p role="status">
                  Loading market price...
                </p>
              ) : quoteError ? (
                <p className="market-error" role="alert">
                  {quoteError}
                </p>
              ) : quote && (
                <div aria-live="polite">

                  <p>Latest available price</p>

                  <div className="market-price">
                    {formatPrice(quote.price, quote.currency)}
                  </div>

                  <span className={`market-cache ${quote.cache_status.toLowerCase()}`}>
                    {{
                      PROVIDER: "Provider response",
                      CACHED: "Cached quote",
                      STALE: "Stale quote",
                    }[quote.cache_status]}
                  </span>

                  {quote.cache_status === "STALE" && (
                    <p className="market-error">
                      This price may be outdated.
                    </p>
                  )}

                  <dl className="market-metadata">

                    <div>
                      <dt>Price source</dt>
                      <dd>{quote.provider}</dd>
                    </div>

                    <div>
                      <dt>Data type</dt>
                      <dd>
                        {quote.data_type === "END_OF_DAY"
                          ? "End-of-day"
                          : quote.data_type === "EXCHANGE_RATE"
                            ? "Exchange rate"
                            : quote.data_type}
                      </dd>
                    </div>

                    <div>
                      <dt>Market date</dt>
                      <dd>{quote.market_date}</dd>
                    </div>

                    {quote.market_timestamp && (
                      <div>
                        <dt>Market timestamp</dt>
                        <dd>
                          {formatTimestamp(quote.market_timestamp)}
                        </dd>
                      </div>
                    )}

                    <div>
                      <dt>Fetched at</dt>
                      <dd>{formatTimestamp(quote.fetched_at)}</dd>
                    </div>

                    <div>
                      <dt>Currency</dt>
                      <dd>{quote.currency}</dd>
                    </div>

                  </dl>

                </div>
              )}

              <button
                className="market-button market-full-button"
                disabled={quoteLoading}
                onClick={() => selectAsset(selected)}
              >
                <RefreshCw size={16} />
                Refresh quote
              </button>

              <p className="market-disclaimer">
                Reference prices may be delayed.
                All transactions on Trade.Uzee are virtual.
              </p>

            </>
          )}

        </section>

      </div>

    </div>
  );
}