import { useState } from "react";

import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Wallet,
  ArrowLeftRight,
  Star,
  ChartPie,
  FlaskConical,
  Bell,
  Trophy,
  Receipt,
  ShieldCheck,
  FileText,
  Settings,
  Sun,
  Moon,
  LogOut,
  UserRound,
  Activity,
} from "lucide-react";

import "./dashboard.css";

// Navigation structure for the complete trading platform.
const navigation = [
  {
    label: "Workspace",
    items: [
      ["overview", "Overview", LayoutDashboard],
      ["markets", "Market explorer", ChartNoAxesCombined],
      ["portfolio", "My portfolio", Wallet],
      ["trade", "Trade center", ArrowLeftRight],
      ["watchlist", "Watchlist", Star],
    ],
  },
  {
    label: "Intelligence",
    items: [
      ["analytics", "Analytics", ChartPie],
      ["strategies", "Strategies", FlaskConical],
      ["backtesting", "Backtesting", Activity],
      ["alerts", "Price alerts", Bell],
      ["leaderboard", "Leaderboard", Trophy],
    ],
  },
  {
    label: "Account",
    items: [
      ["transactions", "Transactions", Receipt],
      ["integrity", "Integrity monitor", ShieldCheck],
      ["reports", "Reports", FileText],
      ["profile", "My account", UserRound],
      ["settings", "Settings", Settings],
    ],
  },
];

// Reusable card for displaying financial metrics.
function MetricCard({ title, value, description, color, Icon }) {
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

// Placeholder until real portfolio data is connected.
function Overview() {
  return (
    <>
      <div className="uzee-metrics">
        <MetricCard
          title="Portfolio value"
          value="—"
          description="Market valuation pending"
          color="#d9b568"
          Icon={Wallet}
        />

        <MetricCard
          title="Buying power"
          value="—"
          description="Wallet API pending"
          color="#60a5fa"
          Icon={Wallet}
        />

        <MetricCard
          title="Total return"
          value="—"
          description="Performance data pending"
          color="#34d399"
          Icon={ChartNoAxesCombined}
        />

        <MetricCard
          title="Invested value"
          value="—"
          description="Holdings API pending"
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
            <p>Portfolio history will appear here after integration.</p>
          </div>
        </section>

        <section className="uzee-panel">
          <h2>Asset allocation</h2>

          <div className="uzee-allocation">
            <div className="uzee-empty-donut" />

            <div>
              <h3>Portfolio breakdown</h3>
              <p>Allocation data is not yet available.</p>
            </div>
          </div>
        </section>
      </div>

      <section className="uzee-panel">
        <h2>Portfolio holdings</h2>

        <div className="uzee-table-wrap">
          <table>
            <thead>
              <tr>
                <th>Asset</th>
                <th>Quantity</th>
                <th>Market value</th>
                <th>Profit / Loss</th>
                <th>Weight</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td colSpan={5}>
                  Holdings data is not yet connected.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

export default function Dashboard({ session, onLogout }) {
  const [page, setPage] = useState("overview");
  const [lightMode, setLightMode] = useState(false);

  const user = session.profile;

  const selectedItem = navigation
    .flatMap(group => group.items)
    .find(item => item[0] === page);

  const pageTitle = selectedItem?.[1] || "Overview";

  return (
    <div className={`uzee-dashboard ${lightMode ? "uzee-light" : ""}`}>

      <aside className="uzee-sidebar">

        <div className="uzee-brand">
          <ChartNoAxesCombined size={28} />
          <span>Trade.<b>Uzee</b></span>
        </div>

        <nav aria-label="Dashboard navigation">
          {navigation.map(group => (
            <div className="uzee-nav-group" key={group.label}>

              <p>{group.label}</p>

              {group.items.map(([id, label, Icon]) => (
                <button
                  key={id}
                  className={page === id ? "uzee-selected" : ""}
                  aria-current={page === id ? "page" : undefined}
                  onClick={() => setPage(id)}
                >
                  <Icon size={18} />
                  {label}
                </button>
              ))}

            </div>
          ))}
        </nav>

        <div className="uzee-user">
          <UserRound size={21} />
          <div>
            <strong>{user.full_name}</strong>
            <small>Virtual trading account</small>
          </div>
        </div>

        <button className="uzee-logout" onClick={onLogout}>
          <LogOut size={18} />
          Sign out
        </button>

      </aside>

      <main className="uzee-main">

        <header className="uzee-header">

          <div>
            <h1>{pageTitle}</h1>
            <p>Welcome, {user.full_name}</p>
          </div>

          <div className="uzee-header-actions">

            <span className="uzee-mode">
              <Activity size={15} />
              Paper trading
            </span>

            <button
              className="uzee-theme-button"
              aria-label="Switch colour theme"
              onClick={() => setLightMode(value => !value)}
            >
              {lightMode ? <Moon size={20} /> : <Sun size={20} />}
            </button>

          </div>

        </header>

        {page === "overview" ? (
          <Overview />
        ) : page === "profile" ? (
          <section className="uzee-panel">
            <h2>Account information</h2>
            <p>Name: {user.full_name}</p>
            <p>Email: {user.email}</p>
            <p>Status: {user.is_active ? "Active" : "Inactive"}</p>
          </section>
        ) : page === "settings" ? (
          <section className="uzee-panel">
            <h2>Appearance</h2>
            <button
              className="uzee-theme-button"
              onClick={() => setLightMode(value => !value)}
            >
              Switch to {lightMode ? "dark" : "light"} mode
            </button>
          </section>
        ) : (
          <section className="uzee-panel uzee-module-empty">
            <ChartNoAxesCombined size={42} />
            <h2>{pageTitle}</h2>
            <p>This module is under development.</p>
          </section>
        )}

      </main>

    </div>
  );
}