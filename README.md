# Global Market Heatmap (Global Equity Market Dashboard)

**Status:** Working   ·   **Demo:** none (local Streamlit dashboard `dashboard_streamlit.py`)   ·   **Repo:** [GitHub](https://github.com/RaajitSingh1306/Global-Equity-Market-Dashboard)

Risk-return monitor for 37 hand-picked large-cap Indian (24 NSE) and US (13) stocks over a 3-year window (`2023-12-11` to `2026-12-11`), rendered in an interactive Streamlit dashboard. Across the tracked snapshot (`data/results.json`), **median US 3Y CAGR is 20.79% (Sharpe `0.70`) vs median India 8.47% (Sharpe `0.20`)** in local currencies.

> Note: Folder name is `Global Market HeatMap`; GitHub repo name is `Global-Equity-Market-Dashboard`.

## Problem

Retail investors and analysts comparing large-cap Indian and US equities need a single view of market-cap scale, 3-year CAGR, Sharpe, volatility, and drawdown without mixing INR and USD market caps. This project supports **cross-market screening and visualization**.

## Dataset

- **Source:** Yahoo Finance (`yfinance`, `auto_adjust=True`) for symbols listed in `tickers.txt`, plus `INR=X` FX rate for market-cap conversion.
- **Size & time range:** 37 of 37 symbols (`2023-12-11` to `2026-12-11`, 3-year trailing window).
- **Target:** Descriptive risk-return metrics (CAGR, Sharpe, Max DD, annualized volatility, 1-day change).
- **License:** Yahoo Finance public market data terms.

## Data transformations

- **FX alignment:** Market caps converted to USD using `INR=X` fetched in the same run (aborts if missing).
- **Jump guard:** Automated single-day log-return check (`|log(P_t/P_{t-1})| > 0.45`) quarantines unadjusted corporate-action series (`Status = quarantined_jump`). Warning threshold (`> 0.25`) flags `NVDA` (`0.2737` on `2026-11-23`, `$125.33 -> $164.79` adj. close, `+31.48%`); cross-checked against secondary sources (`2026-11-20` close `$125.53` -> `2026-11-23` close `$165.05`, same `0.2737` log move), confirming a real move rather than a data error.
- **Metrics:** Calendar-year CAGR (`days/365.25`), currency-matched Sharpe (`6.5%` INR / `4.25%` USD), price-based max drawdown.

## Data limitations

- **Selection & survivorship bias:** Hand-picked today's large caps — not representative of the Indian or US market.
- **Local-currency returns:** CAGR/Sharpe/drawdown are not FX-adjusted across INR vs USD.
- **Unadjusted corporate actions:** `TMPV.NS` (Tata Motors demerger) is excluded in `tickers.txt` due to unadjusted Yahoo history.

## Approach

- **Pipeline:** `main.py` → `fetch_data.py` → `make_results.py` → `build_readme.py` → `dashboard_streamlit.py`.
- **Why chosen:** Simple, self-contained Streamlit app with strict offline verification (`main.py --check`) and zero silent symbol failures.

## System design and implementation

```mermaid
flowchart LR
    A[tickers.txt + Yahoo Finance] --> B[fetch_data.py<br/>FX + Jump Guard + KPIs]
    B --> C[data/heatmap_data.csv<br/>+ run_meta.json]
    C --> D[make_results.py<br/>data/results.json]
    D --> E[build_readme.py +<br/>dashboard_streamlit.py]
```

| Layer | Stack |
| --- | --- |
| Data & Metrics | Python, yfinance, pandas, numpy |
| UI & BI | Streamlit (treemap, scatter, sector bars, table) |
| Verification | pytest, GitHub Actions CI (`main.py --check`) |

## Repository layout

```text
Global Market HeatMap/
├── main.py                 # CLI entry point (--check)
├── fetch_data.py           # yfinance fetch, KPIs, jump guard, USD conversion
├── make_results.py         # CSV + run_meta.json -> data/results.json
├── build_readme.py         # Updates generated RESULTS block in README.md
├── dashboard_streamlit.py  # Interactive Streamlit dashboard
├── tickers.txt             # 37-stock NSE (.NS) and US universe
├── data/                   # heatmap_data.csv, run_meta.json, results.json
└── tests/                  # Offline unit & README sync tests (test_heatmap.py)
```

## How to run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Offline check & tests (matches CI)
python main.py --check
python -m pytest -q

# 3. Refresh data & launch dashboard
python main.py
streamlit run dashboard_streamlit.py
```

**Expected output:** `main.py --check` prints `PASS        README.md Results block matches data/results.json`.

## Results and findings

<!-- RESULTS:START -->

Run 2026-12-13 15:52 UTC | price history 2023-12-11 to 2026-12-11 | 37 of 37 symbols with data (24 India, 13 United States) | risk-free rate 6.5% INR / 4.25% USD | USD/INR 92.42 (market cap only)

Python 3.15.2, pandas 3.1.1, numpy 2.5.5, yfinance 1.8.0

| Metric | Highest 3 | Lowest 3 | Median India | Median US |
|---|---|---|---|---|
| 3Y CAGR (%) | NVDA 39.07, GS 33.87, META 27.59 | ITC -7.69, TCS -7.20, INFY -3.53 | 8.47 | 20.79 |
| Sharpe | GS 0.97, JPM 0.93, JNJ 0.92 | ITC -0.65, TCS -0.44, HINDUNILVR -0.32 | 0.20 | 0.70 |
| Max drawdown (%) | JNJ -14.45, JSWSTEEL -14.95, ICICIBANK -18.37 | TSLA -53.77, TCS -53.39, INFY -48.17 | -30.62 | -31.03 |
| Annualised volatility (%) | TSLA 58.91, NVDA 51.87, META 39.33 | JNJ 18.98, ITC 19.61, SUNPHARMA 19.95 | 24.43 | 27.06 |

Values are sorted numerically, so for max drawdown 'highest' means the shallowest.

1-day change at run time: -5.53% to 5.85% (middle half -0.88% to 0.84%). Gainers: META 5.85, AXISBANK 3.05, BAJAJ-AUTO 2.20. Losers: CVX -5.53, XOM -5.26, DRREDDY -3.47.

Market cap (USD): total 22176 bn, India 6.1% of it. Largest: AAPL 4921 bn, GOOGL 3305 bn, MSFT 3267 bn.

| Sector | Stocks | Mean CAGR (%) | Mean Sharpe |
|---|---|---|---|
| Financial Services | 8 | 18.24 | 0.56 |
| Technology | 8 | 10.39 | 0.21 |
| Healthcare | 5 | 12.28 | 0.41 |
| Energy | 4 | 11.75 | 0.36 |
| Consumer Cyclical | 3 | 15.15 | 0.45 |
| Consumer Defensive | 3 | -2.71 | -0.36 |
| Basic Materials | 2 | 13.00 | 0.36 |
| Communication Services | 2 | 27.32 | 0.74 |
| Utilities | 2 | 7.22 | 0.15 |

<!-- RESULTS:END -->

**What didn't work / bugs fixed:**
- Earlier versions mixed INR and USD market caps, computed max drawdown from compounded log returns, and silently dropped failed tickers. All three were fixed in `fetch_data.py`.

## Project limitations

- **Snapshot, not streaming:** Metrics reflect the latest `main.py` run.
- **Log files present:** `run.log` and `run_out.log` sit in the repo root (recommended for cleanup).

## Possible upgrades

1. **Add FX-adjusted USD returns** for apples-to-apples India vs US comparison.
2. **Use time-varying sovereign yield curves** instead of static `6.5%` / `4.25%` risk-free rates.
3. **Remove committed `run.log` / `run_out.log`** and align repo/folder naming.
4. **Deploy Streamlit app** (Community Cloud) with scheduled GitHub Actions data refresh.

## License

[MIT License](LICENSE). Educational project, not investment advice.
