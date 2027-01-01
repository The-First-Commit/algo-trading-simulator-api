# Portfolio and Performance Analytics — Week 1 Calculation Specification

> **Status:** Week 1 Specification (Design & Contract Phase — no portfolio API endpoints or database changes implemented yet).  
> **Branch:** `feature/portfolio`  
> **Related Backend Models (on `main`):** `User`, `Wallet`, `Asset`, `Holding`, `Transaction`

---

## 1. Overview & Existing Backend Alignment

This specification defines the financial formulas, edge-case rules, and frontend JSON contracts for the **Portfolio and Performance Analytics** module of the Algorithmic Trading Simulator API.

### 1.1 Alignment with Existing Models (`origin/main`)

The database schema and SQLAlchemy models already merged on `main` define the following financial primitives:

| Model | Relevant Fields & Constraints | Role in Portfolio Analytics |
|---|---|---|
| **`Wallet`** (`wallets`) | `balance: Numeric(24, 8) >= 0`, `currency = 'USD'` | Provides `available_cash`. New users start with `Decimal("10000.00000000")` USD. |
| **`Asset`** (`assets`) | `symbol`, `name`, `asset_type` (`STOCK` \| `CRYPTO`), `exchange`, `quote_currency = 'USD'` | Provides asset metadata for holdings display. |
| **`Holding`** (`holdings`) | `quantity: Numeric(24, 8) >= 0`, `cost_basis: Numeric(24, 8) >= 0`, `average_buy_price` property | Tracks open unit quantity and remaining acquisition cost per `(wallet_id, asset_id)`. Enforces `(quantity = 0 AND cost_basis = 0) OR (quantity > 0 AND cost_basis > 0)`. |
| **`Transaction`** (`transactions`) | `transaction_type` (`INITIAL_CREDIT` \| `BUY` \| `SELL`), `quantity`, `unit_price`, `total_amount = round(quantity * unit_price, 8)`, `created_at` | Append-only ledger (`trg_transactions_immutable` trigger). Source of truth for cash flows and chronological realized-gain calculation. |

### 1.2 Decimal Precision & JSON Serialization

- All internal arithmetic uses Python `decimal.Decimal` matching PostgreSQL `Numeric(24, 8)` (up to 16 integer digits and 8 fractional digits).
- Never use binary `float` for monetary amounts, quantities, unit prices, or cost basis.
- All financial decimal values in JSON payloads are serialized as **strings** (for example `"1440.00000000"`) to avoid IEEE-754 floating-point precision loss in JavaScript/TypeScript clients, consistent with `WalletResponse` in `app/schemas/auth.py` and `docs/API_EXAMPLES.md`.
- Unavailable market-dependent values are represented as JSON `null` (never `"0"` or `"0.00000000"`).

---

## 2. Financial Calculations

### A. Weighted Average Cost (WAC)

#### Formula

$$\text{Weighted Average Cost} = \frac{\text{Total Remaining Cost Basis}}{\text{Total Remaining Quantity}}$$

Note: `Holding.average_buy_price` in `app/models/holding.py` already implements this guard:
- If `quantity == 0`, return `Decimal("0")`.
- Otherwise, return `cost_basis / quantity`.

#### How Multiple Purchases (`BUY`) Affect Average Cost

When a user buys additional units $q_{\text{buy}} > 0$ at unit price $p_{\text{buy}} > 0$:

$$\text{Buy Cost} = \text{round}(q_{\text{buy}} \times p_{\text{buy}}, 8)$$

$$\text{New Remaining Quantity} = Q_{\text{prev}} + q_{\text{buy}}$$

$$\text{New Remaining Cost Basis} = C_{\text{prev}} + \text{Buy Cost}$$

$$\text{New Weighted Average Cost} = \frac{C_{\text{prev}} + \text{Buy Cost}}{Q_{\text{prev}} + q_{\text{buy}}}$$

- Buying at a higher price than the current average pulls the Weighted Average Cost **up**.
- Buying at a lower price pulls the Weighted Average Cost **down**, weighted by the quantity bought in each order.

#### How Selling (`SELL`) Affects Remaining Cost Basis

When a user sells $q_{\text{sell}}$ units ($0 < q_{\text{sell}} \le Q_{\text{prev}}$):

$$\text{Cost Basis of Units Sold} = \left(\frac{C_{\text{prev}}}{Q_{\text{prev}}}\right) \times q_{\text{sell}} = \text{WAC}_{\text{before\_sell}} \times q_{\text{sell}}$$

$$\text{New Remaining Quantity} = Q_{\text{prev}} - q_{\text{sell}}$$

$$\text{New Remaining Cost Basis} = C_{\text{prev}} - \text{Cost Basis of Units Sold}$$

- **Partial sale ($q_{\text{sell}} < Q_{\text{prev}}$):** Both remaining quantity and remaining cost basis decrease proportionally, so the **Weighted Average Cost per remaining unit remains unchanged** (subject only to 8-decimal rounding).
- **Full sale ($q_{\text{sell}} = Q_{\text{prev}}$):** Both `remaining_quantity` and `remaining_cost_basis` become `Decimal("0.00000000")`, satisfying the database constraint `ck_holdings_quantity_cost`.

#### Numerical Example (Multiple Buys + Partial Sell on `AAPL`)

1. **Buy 1:** Purchase `10` shares of `AAPL` at `$150.00`:
   - `quantity = 10.00000000`
   - `cost_basis = 10 * 150.00 = 1500.00000000`
   - `average_cost = 1500.00 / 10 = 150.00000000`
2. **Buy 2:** Purchase `5` more shares of `AAPL` at `$180.00` (`buy_cost = 5 * 180.00 = 900.00`):
   - `quantity = 10 + 5 = 15.00000000`
   - `cost_basis = 1500.00 + 900.00 = 2400.00000000`
   - `average_cost = 2400.00 / 15 = 160.00000000`
3. **Partial Sell:** Sell `6` shares of `AAPL` at `$200.00`:
   - `cost_basis_sold = 160.00 * 6 = 960.00000000`
   - `remaining_quantity = 15 - 6 = 9.00000000`
   - `remaining_cost_basis = 2400.00 - 960.00 = 1440.00000000`
   - `average_cost = 1440.00 / 9 = 160.00000000` (unchanged)

---

### B. Realized Gains

#### Formula

$$\text{Realized Gain} = \text{Net Sale Proceeds} - \text{Cost Basis of Units Sold}$$

Where:
- $\text{Gross Sale Proceeds} = \text{round}(q_{\text{sell}} \times p_{\text{sell}}, 8)$ (stored as `Transaction.total_amount` for `SELL` rows).
- $\text{Net Sale Proceeds} = \text{Gross Sale Proceeds} - \text{Fees}$. Under the current `Transaction` schema (which has no fee column), $\text{Fees} = 0$, so $\text{Net Sale Proceeds} = \text{total\_amount}$.
- $\text{Cost Basis of Units Sold} = \text{WAC}_{\text{before\_sell}} \times q_{\text{sell}}$.

Portfolio-level **Total Realized Gains** is the sum of realized gains (and losses, if negative) across all `SELL` transactions for the wallet, replayed in chronological order (`created_at ASC`):

$$\text{Total Realized Gains} = \sum_{i \in \text{SELL}} \left(\text{Net Sale Proceeds}_i - \text{Cost Basis of Units Sold}_i\right)$$

#### Numerical Examples

- **Realized Gain (continuing `AAPL` partial sell):**
  - Sold `6` shares at `$200.00`, with pre-sale `WAC = $160.00`:
  - `net_sale_proceeds = 6 * 200.00 = 1200.00000000`
  - `cost_basis_sold = 6 * 160.00 = 960.00000000`
  - `realized_gain = 1200.00 - 960.00 = +240.00000000`
- **Realized Loss (example `TSLA` sale below cost):**
  - Bought `4` shares at `$250.00` (`cost_basis = 1000.00`, `WAC = 250.00`).
  - Sold `2` shares at `$220.00`:
  - `net_sale_proceeds = 2 * 220.00 = 440.00000000`
  - `cost_basis_sold = 2 * 250.00 = 500.00000000`
  - `realized_gain = 440.00 - 500.00 = -60.00000000` (a `$60.00` realized loss)

---

### C. Unrealized Gains

#### Formula

$$\text{Market Value} = \text{Remaining Quantity} \times \text{Current Market Price}$$

$$\text{Unrealized Gain} = \text{Current Market Value} - \text{Remaining Cost Basis}$$

$$\text{Unrealized Gain \%} = \begin{cases} \left(\dfrac{\text{Unrealized Gain}}{\text{Remaining Cost Basis}}\right) \times 100 & \text{if } \text{Remaining Cost Basis} > 0 \text{ and quote is available} \\ \text{null} & \text{otherwise} \end{cases}$$

#### How Unrealized Gains Change with Market Prices

- Unrealized gain/loss measures the open ("paper") profit or loss on units currently held.
- It updates dynamically whenever the asset's live market quote changes, **without** modifying `Holding.cost_basis` or creating a `Transaction` record.
- When `current_market_price > average_cost`, `unrealized_pnl > 0` (unrealized profit).
- When `current_market_price < average_cost`, `unrealized_pnl < 0` (unrealized loss).
- When shares are later sold, the realized portion moves out of unrealized gains into realized gains.

#### Numerical Example (Price Changes on Remaining `9` `AAPL` Shares)

Remaining `AAPL` holding: `quantity = 9.00000000`, `remaining_cost_basis = 1440.00000000`, `average_cost = 160.00000000`.

1. **Market price rises to `$190.00`:**
   - `market_value = 9 * 190.00 = 1710.00000000`
   - `unrealized_pnl = 1710.00 - 1440.00 = +270.00000000`
   - `unrealized_pnl_pct = (270.00 / 1440.00) * 100 = 18.75` (`+18.75%`)
2. **Market price falls to `$150.00`:**
   - `market_value = 9 * 150.00 = 1350.00000000`
   - `unrealized_pnl = 1350.00 - 1440.00 = -90.00000000`
   - `unrealized_pnl_pct = (-90.00 / 1440.00) * 100 = -6.25` (`-6.25%`)

---

### D. Handling Missing Market Quotes

#### Core Rule

**Never treat a missing or unavailable market quote as `$0.00`.**  
Using `0` as a fallback price would falsely display `market_value = "$0.00000000"` and `unrealized_pnl_pct = "-100.00"`, misleading users and corrupting portfolio totals.

#### Asset / Holding-Level Representation (`quote_status: "UNAVAILABLE"`)

When an asset's current market price cannot be fetched (for example, external API timeout, rate limit, or delisted/unquoted symbol):

- `quote_status`: `"UNAVAILABLE"`
- `current_market_price`: `null`
- `market_value`: `null`
- `unrealized_pnl`: `null`
- `unrealized_pnl_pct`: `null`
- `allocation_pct`: `null`
- Cost-based fields remain populated from the database because they do not depend on live quotes:
  - `quantity`: valid decimal string (e.g. `"5.00000000"`)
  - `average_cost`: valid decimal string (e.g. `"130.00000000"`)
  - `remaining_cost_basis`: valid decimal string (e.g. `"650.00000000"`)

Example holding object with an unavailable quote:

```json
{
  "symbol": "NVDA",
  "name": "NVIDIA Corporation",
  "asset_type": "STOCK",
  "exchange": "NASDAQ",
  "quote_currency": "USD",
  "quantity": "5.00000000",
  "average_cost": "130.00000000",
  "remaining_cost_basis": "650.00000000",
  "current_market_price": null,
  "market_value": null,
  "unrealized_pnl": null,
  "unrealized_pnl_pct": null,
  "allocation_pct": null,
  "quote_status": "UNAVAILABLE"
}
```

#### Effect on Portfolio Summary Calculations

When **one or more** open holdings have `quote_status: "UNAVAILABLE"`:

- **Always computable (quote-independent):**
  - `available_cash` (`wallet.balance`)
  - `total_invested_amount` (sum of `remaining_cost_basis` across all open holdings)
  - `total_realized_gains` (computed from historical `SELL` transactions)
- **Quote-dependent aggregates (`total_holdings_market_value`, `total_portfolio_value`, `total_unrealized_gains`, `overall_pnl`, `overall_pnl_pct`):**
  - **Recommended Default (Strict Null Policy):** Set `total_portfolio_value`, `total_unrealized_gains`, `overall_pnl`, and `overall_pnl_pct` to `null`, with `valuation_status: "UNAVAILABLE"` (or `"PARTIAL"` alongside `has_missing_quotes: true` and `missing_quote_count > 0`). This prevents silently understating portfolio value by omitting unquoted assets.
  - **Alternative (Partial Valuation — requires confirmation from Sidharth):** Sum only the holdings whose quotes are `"AVAILABLE"`, set `valuation_status: "PARTIAL"`, and display a UI warning indicating how much cost basis (`unquoted_invested_amount`) is excluded.

Example summary object under the **Strict Null Policy** when `NVDA` (`$650.00` cost basis) lacks a quote:

```json
{
  "currency": "USD",
  "total_portfolio_value": null,
  "total_holdings_market_value": null,
  "total_invested_amount": "5090.00000000",
  "total_realized_gains": "240.00000000",
  "total_unrealized_gains": null,
  "available_cash": "5150.00000000",
  "overall_pnl": null,
  "overall_pnl_pct": null,
  "valuation_status": "UNAVAILABLE",
  "has_missing_quotes": true,
  "missing_quote_count": 1
}
```

---

### E. Handling Zero Investment

A portfolio has **zero investment** when the user has not purchased any assets yet, or has completely exited all positions (`total_invested_amount == Decimal("0")`, no open holdings with `quantity > 0`).

#### Rules & Division-by-Zero Prevention

1. **Holdings list:** Returns `"holdings": []` (empty list, `count: 0`).
2. **Weighted Average Cost:** Guard `if quantity == 0: return Decimal("0")` (already present in `Holding.average_buy_price`).
3. **Portfolio Summary Values:**
   - `available_cash`: `"10000.00000000"` (or current wallet balance after any realized gains/losses)
   - `total_invested_amount`: `"0.00000000"`
   - `total_holdings_market_value`: `"0.00000000"`
   - `total_portfolio_value`: `available_cash + 0` (e.g. `"10000.00000000"`)
   - `total_unrealized_gains`: `"0.00000000"`
   - `total_realized_gains`: `"0.00000000"` (or cumulative realized PnL if the user previously bought and sold all positions)
   - `overall_pnl`: `total_realized_gains + Decimal("0")`
4. **Percentages when Denominator is Zero (Return `null`, NOT `0`):**
   - **Holdings `unrealized_pnl_pct`:** If `remaining_cost_basis == 0`, return `null` (avoid dividing by zero).
   - **Summary `unrealized_pnl_pct`:** `total_unrealized_gains / total_invested_amount * 100`. When `total_invested_amount == 0`, return `null` (there is no active investment to measure return against; showing `"0.00%"` would be misleading if the user previously exited positions with realized gains/losses, and mathematically undefined when `0 / 0`).
   - **Holding `allocation_pct`:** `market_value / total_holdings_market_value * 100`. When `total_holdings_market_value == 0`, return `null` (no holdings to allocate across).
   - **Overall return (`overall_pnl_pct`):** If measured against `initial_deposit` (`$10,000`), it is `(overall_pnl / initial_deposit) * 100` (guarded with `if initial_deposit == 0: null`); if measured against `total_invested_amount`, it is `null` when `total_invested_amount == 0`.

Example summary object for a brand-new user with zero trades:

```json
{
  "currency": "USD",
  "initial_deposit": "10000.00000000",
  "total_portfolio_value": "10000.00000000",
  "total_holdings_market_value": "0.00000000",
  "total_invested_amount": "0.00000000",
  "total_realized_gains": "0.00000000",
  "total_unrealized_gains": "0.00000000",
  "available_cash": "10000.00000000",
  "overall_pnl": "0.00000000",
  "unrealized_pnl_pct": null,
  "overall_pnl_pct": "0.00",
  "valuation_status": "COMPLETE",
  "has_missing_quotes": false,
  "missing_quote_count": 0
}
```

---

## 3. Summary-Level Aggregation Formulas (Consistent Baseline)

For an illustrative portfolio with all quotes available (`sample_holdings.json` + `sample_summary.json` + `sample_performance_chart.json`):

1. **Total Invested Amount (Open Cost Basis):**
   $$\text{Total Invested Amount} = \sum_{h \in \text{open holdings}} h.\text{remaining\_cost\_basis}$$
   Example: `1440.00 + 3000.00 + 650.00 = 5090.00000000`

2. **Total Holdings Market Value:**
   $$\text{Total Holdings Market Value} = \sum_{h \in \text{open holdings}} h.\text{market\_value}$$
   Example: `1710.00 + 3200.00 + 700.00 = 5610.00000000`

3. **Total Portfolio Value (Net Account Equity):**
   $$\text{Total Portfolio Value} = \text{Available Cash} + \text{Total Holdings Market Value}$$
   Example: `5150.00 + 5610.00 = 10760.00000000`

4. **Total Unrealized Gains:**
   $$\text{Total Unrealized Gains} = \sum_{h \in \text{open holdings}} h.\text{unrealized\_pnl} = \text{Total Holdings Market Value} - \text{Total Invested Amount}$$
   Example: `270.00 + 200.00 + 50.00 = 520.00000000`

5. **Overall Profit / Loss:**
   $$\text{Overall P/L} = \text{Total Realized Gains} + \text{Total Unrealized Gains}$$
   Example: `240.00 + 520.00 = 760.00000000`

6. **Accounting Reconciliation Check:**
   $$\text{Initial Deposit} + \text{Overall P/L} = 10000.00 + 760.00 = 10760.00 = \text{Total Portfolio Value}$$
   $$\text{Available Cash} + \text{Total Invested Amount} - \text{Total Realized Gains} = 5150.00 + 5090.00 - 240.00 = 10000.00 = \text{Initial Deposit}$$

---

## 4. Assumptions & Decisions Requiring Confirmation from Sidharth

Before implementing Week 2/3 portfolio services and endpoints, please confirm the following design decisions with **Sidharth**:

1. **Transaction Fees / Commissions:**
   - *Current assumption:* Zero fees (`0.00000000`), matching the existing `Transaction` model (`total_amount = round(quantity * unit_price, 8)` with no `fee` column).
   - *Confirm:* Should Week 2/3 assume zero fees, or will a `fee` column be added to `transactions`?

2. **Cost-Basis Accounting Method:**
   - *Current assumption:* **Weighted Average Cost (WAC)**, matching `Holding.average_buy_price` in `app/models/holding.py`.
   - *Confirm:* Confirm WAC is the single required method (rather than FIFO or LIFO tax lots).

3. **Source of Realized Gains (`transactions` Replay vs. Stored Column):**
   - *Current observation:* `Transaction` on `main` does not store `realized_pnl` or `cost_basis_sold` on `SELL` rows, and the table is append-only (`trg_transactions_immutable`).
   - *Confirm:* Should `portfolio` compute `total_realized_gains` by replaying `transactions` chronologically (`ORDER BY created_at ASC, id ASC`), or will `feature/trading-engine` / a new migration persist `realized_pnl` per `SELL` transaction?

4. **Aggregate Summary Behavior When One Holding Has a Missing Quote:**
   - *Current recommendation:* **Strict Null Policy** — set `total_portfolio_value`, `total_holdings_market_value`, `total_unrealized_gains`, and `overall_pnl` to `null` if any open holding lacks a quote, so the portfolio total is never silently understated.
   - *Confirm:* Should `/portfolio/summary` return `null` for those aggregate fields (Strict Null), or return **Partial Valuation** (sum only quoted holdings with `valuation_status: "PARTIAL"` and `missing_quote_count`)?

5. **Decimal Formatting & Rounding Rules in JSON:**
   - *Current assumption:* Quantize monetary amounts and quantities to 8 decimal places (`Numeric(24, 8)`) as strings (`"1440.00000000"`), and percentages to 2 decimal places (`"18.75"`) using `ROUND_HALF_UP`.
   - *Confirm:* Does the frontend want 8 decimal places or 2 decimal places for USD monetary totals (while keeping 8 decimals for crypto quantities)? Also confirm `ROUND_HALF_UP` vs `ROUND_HALF_EVEN`.

6. **Denominator for `overall_pnl_pct` and `allocation_pct`:**
   - *Current assumption:*
     - `overall_pnl_pct` = `(overall_pnl / initial_deposit) * 100` (account return since initial `$10,000` funding; `null` if `initial_deposit == 0`).
     - `unrealized_pnl_pct` (summary) = `(total_unrealized_gains / total_invested_amount) * 100` (`null` if `total_invested_amount == 0`).
     - `allocation_pct` (holding) = `(market_value / total_holdings_market_value) * 100` (`null` if `total_holdings_market_value == 0` or quote unavailable).
   - *Confirm:* Should `allocation_pct` be relative to `total_holdings_market_value` (invested equity only) or `total_portfolio_value` (including cash)?

7. **Zero-Quantity Holdings in Table Response:**
   - *Current assumption:* Exclude fully sold positions (`quantity == 0`) from `/portfolio/holdings` by default.
   - *Confirm:* Confirm whether closed positions should be omitted from the active holdings table.

8. **Performance Chart Timeframes & Historical Valuation Source:**
   - *Current assumption:* Daily `YYYY-MM-DD` UTC data points (`date`, `portfolio_value`, `invested_value`, `profit_loss`).
   - *Confirm:* Which timeframe query parameters (`7D`, `1M`, `3M`, `ALL`) are expected in Week 2/3, and whether historical daily prices will be provided by `feature/market-data` or stored as daily portfolio snapshots.
