import { useEffect, useState } from "react";

import {
  Wallet,
  ChartPie,
  ChartNoAxesCombined,
  RefreshCw,
  AlertCircle,
} from "lucide-react";

import { getPortfolio } from "./api";

import {
  formatMoney,
  calculateAllocation,
} from "./portfolioUtils";


// Reusable portfolio metric card.
function MetricCard({
  title,
  value,
  description,
  color,
  Icon,
}) {
  return (
    <article
      className="uzee-metric"
      style={{ "--accent": color }}
    >
      <div className="uzee-metric-top">
        <span>{title}</span>
        <Icon size={19} />
      </div>

      <strong>{value}</strong>
      <small>{description}</small>
    </article>
  );
}


// Display allocation using a compact doughnut chart.
function AllocationChart({ portfolio }) {
  const categories = calculateAllocation(portfolio);

  let offset = 0;

  const segments = categories
    .filter(item => item.percentage > 0)
    .map(item => {
      const start = offset;
      offset += item.percentage;

      return (
        `${item.color} ${start}% ${offset}%`
      );
    });

  // Preserve any remainder caused by percentage rounding.
  if (offset < 100) {
    segments.push(
      `var(--border) ${offset}% 100%`
    );
  }

  const background = segments.length
    ? `conic-gradient(${segments.join(", ")})`
    : "var(--border)";

  return (
    <section className="uzee-panel">
      <h2>Asset allocation</h2>

      <div className="uzee-allocation">

        <div
          className="uzee-live-donut"
          style={{ background }}
          aria-hidden="true"
        >
          <div className="uzee-donut-center">
            <strong>{portfolio.holdings_count}</strong>
            <small>Assets</small>
          </div>
        </div>

        <div className="uzee-allocation-legend">

          {categories.map(item => (
            <div
              className="uzee-allocation-item"
              key={item.name}
            >
              <span
                className="uzee-allocation-dot"
                style={{ background: item.color }}
              />

              <span>{item.name}</span>

              <strong>
                {item.percentage.toFixed(2)}%
              </strong>
            </div>
          ))}

        </div>
      </div>

      <p>
        Allocation is based on available cash
        and asset acquisition costs.
      </p>
    </section>
  );
}


// Load the authenticated user's actual portfolio.
export default function PortfolioOverview({ token }) {
  const [portfolio, setPortfolio] = useState(null);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [refreshKey, setRefreshKey] = useState(0);


  useEffect(() => {

    let active = true;

    async function loadPortfolio() {
      setLoading(true);
      setError("");
      setPortfolio(null);

      try {
        const data = await getPortfolio(token);

        if (active) {
          setPortfolio(data);
        }

      } catch (requestError) {

        if (active) {
          setError(requestError.message);
        }

      } finally {

        if (active) {
          setLoading(false);
        }
      }
    }

    loadPortfolio();

    // Ignore old requests when leaving the dashboard.
    return () => {
      active = false;
    };

  }, [token, refreshKey]);


  function refreshPortfolio() {
    setRefreshKey(value => value + 1);
  }


  if (loading) {
    return (
      <section
        className="uzee-panel uzee-module-empty"
        role="status"
      >
        <RefreshCw
          size={32}
          className="uzee-spinner"
        />

        <h2>Loading your portfolio</h2>

        <p>Retrieving your virtual wallet and holdings.</p>
      </section>
    );
  }


  if (error) {
    return (
      <section
        className="uzee-panel uzee-module-empty"
        role="alert"
      >
        <AlertCircle size={36} />

        <h2>Unable to load portfolio</h2>

        <p>{error}</p>

        <button
          className="uzee-theme-button"
          onClick={refreshPortfolio}
        >
          <RefreshCw size={16} />
          Try again
        </button>
      </section>
    );
  }


  if (!portfolio) {
    return null;
  }


  return (
    <>
      <div className="uzee-portfolio-toolbar">

        <span>
          Virtual trading account · {portfolio.currency}
        </span>

        <button
          className="uzee-theme-button"
          onClick={refreshPortfolio}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </div>

      <div className="uzee-metrics">

        <MetricCard
          title="Portfolio value"
          value={
            portfolio.holdings_count === 0
              ? formatMoney(portfolio.cash_balance)
              : "—"
          }
          description={
            portfolio.holdings_count === 0
              ? "Current cash value"
              : "Market valuation pending"
          }
          color="#d9b568"
          Icon={Wallet}
        />

        <MetricCard
          title="Buying power"
          value={formatMoney(portfolio.cash_balance)}
          description="Available virtual cash"
          color="#60a5fa"
          Icon={Wallet}
        />

        <MetricCard
          title="Total return"
          value="—"
          description="Market pricing pending"
          color="#34d399"
          Icon={ChartNoAxesCombined}
        />

        <MetricCard
          title="Invested cost"
          value={formatMoney(portfolio.invested_cost)}
          description={`${portfolio.holdings_count} active assets`}
          color="#a78bfa"
          Icon={ChartPie}
        />

      </div>


      <div className="uzee-dashboard-grid">

        <section className="uzee-panel">
          <h2>Portfolio performance</h2>

          <div className="uzee-chart-empty">
            <ChartNoAxesCombined size={42} />

            <h3>Performance history</h3>

            <p>
              Performance will become available
              after market pricing and valuation
              history are implemented.
            </p>
          </div>

        </section>

        <AllocationChart portfolio={portfolio} />

      </div>


      <section className="uzee-panel">

        <h2>Portfolio holdings</h2>

        <div className="uzee-table-wrap">

          <table>
            <thead>
              <tr>
                <th>Asset</th>
                <th>Type</th>
                <th>Quantity</th>
                <th>Invested cost</th>
                <th>Market value</th>
                <th>Profit / Loss</th>
              </tr>
            </thead>

            <tbody>

              {portfolio.holdings.length === 0 ? (

                <tr>
                  <td colSpan={6}>
                    No assets held yet.
                    Your virtual wallet is ready for trading.
                  </td>
                </tr>

              ) : (

                portfolio.holdings.map(holding => (

                  <tr key={holding.asset_id}>

                    <td>
                      <strong>{holding.symbol}</strong>
                      <br />
                      <small>{holding.name}</small>
                    </td>

                    <td>{holding.asset_type}</td>

                    <td>{holding.quantity}</td>

                    <td>
                      {formatMoney(holding.cost_basis)}
                    </td>

                    <td>—</td>
                    <td>—</td>

                  </tr>
                ))
              )}

            </tbody>
          </table>

        </div>
      </section>
    </>
  );
}