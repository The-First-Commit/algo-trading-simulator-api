import { useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  ChartNoAxesCombined,
  Eye,
  EyeOff,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  UserRound,
  Wallet,
} from "lucide-react";

import {
  registerUser,
  loginUser,
  getProfile,
} from "./api";

function Brand() {
  return (
    <div className="brand">
      <span className="brand-icon">
        <ChartNoAxesCombined size={24} />
      </span>
      <span>Trade.Uzee</span>
    </div>
  );
}

// Login and registration connected to FastAPI.
function AuthScreen({ onLogin, notice }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const isRegister = mode === "register";

  function updateField(event) {
    const { name, value } = event.target;
    setForm(previous => ({ ...previous, [name]: value }));
  }

  function changeMode(nextMode) {
    setMode(nextMode);
    setError("");
    setSuccess("");
    setForm(previous => ({ ...previous, password: "" }));
  }

  async function handleSubmit(event) {
    event.preventDefault();

    if (pending) return;

    setPending(true);
    setError("");
    setSuccess("");

    try {
      if (isRegister) {
        const result = await registerUser(form);

        changeMode("login");

        const balance = Number(
          result.wallet.balance
        ).toLocaleString("en-US", {
          style: "currency",
          currency: "USD",
        });

        setSuccess(
          `Account created with ${balance} in virtual funds. Sign in to continue.`
        );
      } else {
        const result = await loginUser({
          email: form.email,
          password: form.password,
        });

        const profile = await getProfile(
          result.access_token
        );

        // Keep tokens in memory instead of localStorage.
        onLogin({
          token: result.access_token,
          profile,
          expiresAt: Date.now() + result.expires_in * 1000,
        });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="auth-layout">
      <section className="hero-panel">
        <Brand />

        <div className="hero-content">
          <span className="eyebrow">A smarter way to learn trading</span>

          <h1>
            Explore at your pace.<br />
            <span className="hero-accent">
              Learn with every trade.
            </span>
          </h1>

          <p>
            Discover the world of stocks and cryptocurrencies, build your virtual portfolio, and develop your trading skills.
          </p>

          <div className="chart-illustration">
            <svg viewBox="0 0 400 150"
                 role="img"
                 aria-label="Illustrative market chart">

              {[30, 60, 90, 120].map(y => (
                <line key={y}
                      x1="0" y1={y}
                      x2="400" y2={y}
                      stroke="#293c57"
                      strokeDasharray="4 5" />
              ))}

              {[100, 82, 94, 62, 75, 42, 56, 28, 35, 12]
                .map((price, index) => {
                  const opening = index === 0
                    ? 110
                    : [100, 82, 94, 62, 75, 42, 56, 28, 35][index - 1];

                  const color = price < opening
                    ? "#34d399"
                    : "#fb7185";

                  return (
                    <g key={index}>
                      <line
                        x1={20 + index * 40}
                        x2={20 + index * 40}
                        y1={Math.min(price, opening) - 8}
                        y2={Math.max(price, opening) + 8}
                        stroke={color}
                        strokeWidth="2"
                      />
                      <rect
                        x={12 + index * 40}
                        y={Math.min(price, opening)}
                        width="16"
                        height={Math.max(4, Math.abs(price - opening))}
                        rx="2"
                        fill={color}
                      />
                    </g>
                  );
                })}
            </svg>
            <span>Illustrative chart</span>
          </div>

          <div className="feature-strip">
            <span><Wallet size={20} /> $10,000 virtual funds</span>
            <span><ShieldCheck size={20} /> Secure accounts</span>
          </div>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">

          <h2>{isRegister ? "Create your account" : "Welcome back"}</h2>

          <p className="muted">
            {isRegister
              ? "Start your virtual trading journey."
              : "Sign in to your trading account."}
          </p>

          {(success || notice) && (
            <div className="message success" role="status">
              {success || notice}
            </div>
          )}

          {error && (
            <div className="message error" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit}>

            {isRegister && (
              <label>
                Full name
                <input
                  name="full_name"
                  autoComplete="name"
                  value={form.full_name}
                  onChange={updateField}
                  minLength={2}
                  maxLength={150}
                  required
                />
              </label>
            )}

            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={updateField}
                placeholder="you@example.com"
                required
              />
            </label>

            <label>
              Password
              <div className="password-field">
                <input
                  type={showPassword ? "text" : "password"}
                  name="password"
                  autoComplete={
                    isRegister ? "new-password" : "current-password"
                  }
                  value={form.password}
                  onChange={updateField}
                  minLength={isRegister ? 15 : 1}
                  placeholder="Enter password"
                  required
                />

                <button
                  type="button"
                  className="icon-button password-toggle"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </label>

            {isRegister && (
              <small className="muted">
                Use at least 15 characters.
              </small>
            )}

            <button
              className="primary-button"
              type="submit"
              disabled={pending}
            >
              {pending
                ? "Please wait..."
                : isRegister
                  ? "Create account"
                  : "Sign in"}

              <ArrowRight size={18} />
            </button>

          </form>

          <div className="auth-switch">
            {isRegister
              ? "Already have an account?"
              : "New to Trade.Uzee?"}

            <button
              type="button"
              disabled={pending}
              onClick={() => changeMode(
                isRegister ? "login" : "register"
              )}
            >
              {isRegister ? "Sign in" : "Create account"}
            </button>
          </div>

        </div>
      </section>
    </div>
  );
}


// Authenticated application foundation.
// Financial data will be connected in upcoming modules.
function Dashboard({ session, onLogout }) {
  const [page, setPage] = useState("overview");
  const user = session.profile;

  return (
    <div className="dashboard-layout">

      <aside className="sidebar">
        <Brand />

        <nav aria-label="Main navigation">
          <button
            className={page === "overview" ? "selected" : ""}
            onClick={() => setPage("overview")}
          >
            <LayoutDashboard size={20} />
            Overview
          </button>

          <button
            className={page === "profile" ? "selected" : ""}
            onClick={() => setPage("profile")}
          >
            <UserRound size={20} />
            My account
          </button>
        </nav>

        <button className="logout" onClick={onLogout}>
          <LogOut size={18} />
          Sign out
        </button>
      </aside>

      <main className="dashboard-main">

        <header className="dashboard-header">
          <div>
            <span className="eyebrow">VIRTUAL TRADING</span>
            <h1>
              {page === "overview"
                ? `Welcome, ${user.full_name}`
                : "My account"}
            </h1>
          </div>

          <span className="active-badge">
            <Activity size={16} /> Account active
          </span>
        </header>

        {page === "overview" ? (
          <div className="summary-grid">
            <article className="summary-card blue">
              <ShieldCheck size={24} />
              <h3>Authentication</h3>
              <strong>Verified</strong>
              <p>Your secure session is active.</p>
            </article>

            <article className="summary-card purple">
              <Wallet size={24} />
              <h3>Virtual portfolio</h3>
              <strong>Not yet connected</strong>
              <p>Portfolio API integration is upcoming.</p>
            </article>

            <article className="summary-card green">
              <ChartNoAxesCombined size={24} />
              <h3>Market explorer</h3>
              <strong>Coming next</strong>
              <p>Financial price integration is in development.</p>
            </article>
          </div>
        ) : (
          <article className="profile-card">
            <UserRound size={32} />
            <h2>{user.full_name}</h2>
            <p>{user.email}</p>
            <p>Account status: {user.is_active ? "Active" : "Inactive"}</p>
          </article>
        )}

      </main>
    </div>
  );
}


export default function App() {
  const [session, setSession] = useState(null);
  const [notice, setNotice] = useState("");

  // End the local session when the JWT expires.
  useEffect(() => {
    if (!session) return;

    const expiry = setTimeout(() => {
      setSession(null);
      setNotice("Session expired. Please sign in again.");
    }, Math.max(0, session.expiresAt - Date.now()));

    return () => clearTimeout(expiry);
  }, [session]);

  function logout() {
    setSession(null);
    setNotice("You have been signed out.");
  }

  return session
    ? <Dashboard session={session} onLogout={logout} />
    : <AuthScreen
        notice={notice}
        onLogin={newSession => {
          setNotice("");
          setSession(newSession);
        }}
      />;
}
