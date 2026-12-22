# Global Market Heatmap

Risk-return monitor for a hand-picked set of large-cap Indian (NSE) and US stocks. It pulls prices from Yahoo Finance, computes four risk/return metrics per stock over a 3-year window, and shows them in a Streamlit dashboard (treemap, scatter, sector bars, movers, table).

Educational project, not investment advice. The results describe only the stocks in `tickers.txt` over the stated window, not the Indian or US market.

## Quick Start & Repo Layout

```bash
pip install -r requirements.txt
python main.py                  # fetch data -> data/heatmap_data.csv, data/results.json, README.md
python main.py --check          # offline sync check (no network)
python -m pytest -q             # run unit & sync tests
streamlit run dashboard_streamlit.py
```

```text
main.py                 # CLI pipeline entry point (--check, --open-pbix)
fetch_data.py           # yfinance fetch, KPIs, jump guard, USD conversion
make_results.py         # aggregates CSV + run_meta.json -> data/results.json
build_readme.py         # updates the generated Results block in README.md
dashboard_streamlit.py  # interactive Streamlit treemap, scatter & table UI
tickers.txt             # NSE (.NS) and US ticker universe
data/                   # generated heatmap_data.csv, run_meta.json, results.json
tests/test_heatmap.py   # offline unit & README sync tests
```

## Results (generated)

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

This section is written by `build_readme.py` from `data/results.json`, which `make_results.py` computes from one run (`data/heatmap_data.csv` + `data/run_meta.json`). No number in it is typed by hand.

How to read it:
- CAGR, Sharpe, drawdown and volatility are in each stock's local currency (INR for NSE, USD for US). They are not FX-adjusted, so India vs US comparisons include currency effects.
- Sector averages sit on a few stocks each (sizes in the table). They describe this list, not the sector.
- NVDA's history contains two extreme single-day moves in Nov 2026 (one down, one up, both on roughly double the usual volume). The last close was cross-checked against Google Finance and the data was kept, so its volatility, Sharpe and drawdown reflect those days.

## What it does

1. `main.py` (calls `fetch_data.py`) reads `tickers.txt`. For each symbol it asks Yahoo Finance, through `yfinance`, for a quote snapshot (price, previous close, market cap, currency) and 3 years of daily bars.
2. It computes the metrics below and writes `data/heatmap_data.csv` (one row per symbol, with a `Status` column) and `data/run_meta.json` (run time, data date range, USD/INR rate, symbols that failed, library versions).
3. `dashboard_streamlit.py` reads those two files. `make_results.py` and `build_readme.py` produce the Results section above.

Market cap is converted to USD with the Yahoo `INR=X` rate fetched in the same run. The run aborts if that rate cannot be fetched, so the treemap never mixes rupees and dollars.

## Metrics (as implemented in `fetch_data.py`)

| Metric | Definition |
|---|---|
| CAGR | (last close / first close) ^ (1 / years) - 1, with years = calendar days between first and last bar / 365.25 |
| Sharpe | (mean simple daily return - Rf_ccy / 252) / std(simple daily return) * sqrt(252), matching [Finance_KPI](https://github.com/RaajitSingh1306/Finance_Kpi) |
| Annualised volatility | std(simple daily return) * sqrt(252) |
| Max drawdown | minimum over time of (close / running maximum close - 1) |
| Avg volume (30d) | mean volume of the last 30 trading bars |
| 1-day change | (current price - previous close) / previous close, from the quote snapshot at run time |

`Rf_ccy` is currency-matched (`6.5%` INR 10Y G-Sec proxy for NSE stocks, `4.25%` USD 10Y Treasury proxy for US stocks). A stock needs at least 63 daily bars, otherwise its metrics are left blank. Prices are split/dividend-adjusted daily closes (`auto_adjust=True`), with an automated single-day jump guard (`|log(P_t/P_{t-1})| > 0.45`) quarantining unadjusted corporate-action series.

## Dashboard

- Header: price-history range, run time, USD/INR rate, symbols with data.
- Sidebar: country, sector, minimum market cap (USD billions), treemap colour (daily change, CAGR, Sharpe, max drawdown, volatility).
- KPI row: averages over the filtered stocks (local currency), best-CAGR stock, gainers and losers count.
- Treemap: Country > Sector > Ticker, tile area = market cap in USD. The colour scale uses the 5th to 95th percentile of the chosen metric, centred on 0 for change, CAGR and Sharpe.
- Risk vs return scatter: x = max drawdown, y = CAGR, bubble size = Sharpe, one colour per country.
- Sector bars: unweighted mean CAGR and mean Sharpe per sector.
- Top movers (1-day) and a sortable table of all metrics.
- Only rows with Status `ok` are shown.

## Power BI file

`dashboard.pbix` is a single page with one matrix (Sector and Ticker rows, sum of daily change %). It is a starting point, not a finished report. It has no slicers or other visuals, and its refresh source has not been verified.

## Problems found and fixed

- **Market cap currencies:** Indian market caps arrive in INR and were plotted next to US caps in USD, so India dominated the treemap. They are now converted to USD, and the run aborts if the rate is missing.
- **Max drawdown:** it was computed by compounding (1 + log return), which overstates losses on volatile stocks. It is now computed on prices.
- **CAGR years:** it used bar count / 252. It now uses calendar days / 365.25, so NSE and US trading calendars are treated the same.
- **Silent failures:** a failed or empty ticker used to disappear. Every row now has a Status (`ok`, `no_data`, `error`, `quarantined_jump`) and the run logs which symbols had no data.
- **Demerger:** Tata Motors demerged (around 2025-10-14). Yahoo's history for its new symbol (`TMPV.NS`) is not adjusted for that, so the demerger date appeared as a huge one-day crash and distorted every metric. The symbol is excluded in `tickers.txt`, with the reason.

## Limitations

- Hand-picked large caps of today: survivorship and selection bias. Not a market sample.
- Static currency risk-free proxies (`6.5%` INR, `4.25%` USD) rather than time-varying daily sovereign yield curves.
- Local-currency returns, no FX adjustment.
- Yahoo data can contain unadjusted corporate actions (see the demerger above); series with `|log(P_t/P_{t-1})| > 0.45` are automatically quarantined (`Status = quarantined_jump`) and `> 0.25` logged in `run_meta.json`.
- Snapshot, not streaming: values are as of the run (or when `Fetch Latest Yahoo Data` or `Reload Cached CSV` is clicked in the Streamlit sidebar).
- A 3-year window only, with no out-of-sample or statistical testing.

## Claim Table

| Claim | Evidence file | Caveat |
|---|---|---|
| Simple-return Sharpe & volatility aligned with [Finance_KPI](https://github.com/RaajitSingh1306/Finance_Kpi), using currency-matched risk-free rates (`6.5%` INR, `4.25%` USD) | `fetch_data.py`, `tests/test_heatmap.py`, `data/run_meta.json` | Local-currency returns; static sovereign yield proxies |
| All 37 symbols (`24` India, `13` US) convert INR market caps to USD via live `INR=X` and sync every README metric from JSON | `data/heatmap_data.csv`, `data/results.json`, `build_readme.py` | Hand-picked large-cap universe (`tickers.txt`), not an index |
| Headless default CLI (`python main.py`) chains fetch -> `results.json` -> `README.md`, with offline `--check` verified in CI | `main.py`, `.github/workflows/ci.yml` | Opt-in `--open-pbix` launches Power BI Desktop locally |

## Run it

```bash
git clone https://github.com/RaajitSingh1306/Global-Equity-Market-Dashboard.git
cd Global-Equity-Market-Dashboard
python -m venv venv
# Linux / macOS: source venv/bin/activate | Windows (PowerShell): .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py                  # headless default: fetch -> data/heatmap_data.csv, data/results.json, README.md
python main.py --check          # offline verification (seconds)
python -m pytest -q
streamlit run dashboard_streamlit.py
```

With uv, prefix each command with `uv run`. Pass `python main.py --open-pbix` on Windows or macOS to also open `dashboard.pbix` in Power BI Desktop. The versions used for the run are in the Results header; the dashboard was tested with streamlit 1.67.0 and plotly 7.2.0.

## Files

| File | Purpose |
|---|---|
| `tickers.txt` | Symbols to fetch (`.NS` = NSE); excluded symbols are commented with the reason |
| `main.py` | Headless-by-default pipeline entry point (`--open-pbix` opens Power BI, `--check` verifies sync) |
| `fetch_data.py` | Fetch, metrics, USD conversion, CSV and run metadata |
| `dashboard_streamlit.py` | Streamlit dashboard |
| `make_results.py` | Computes `data/results.json` from the CSV and run metadata |
| `build_readme.py` | Writes the Results section of this file from `data/results.json` |
| `dashboard.pbix` | Power BI starter file (one matrix) |
| `data/` | `heatmap_data.csv`, `run_meta.json`, `results.json` from the latest run |
| `tests/test_heatmap.py` | 4 offline unit & sync tests (Sharpe, jump guard, CLI default, README parity) |
| `.github/workflows/ci.yml` | GitHub Actions CI running `python main.py --check && python -m pytest -q` |
| `fresh_clone_test.sh` | Fresh-clone verification script |
| `requirements.txt`, `LICENSE` | Python dependencies and MIT license |

## Testing & CI

`tests/test_heatmap.py` runs 4 offline tests covering per-currency simple-return Sharpe parity with `Finance_KPI`, the corporate-action jump guard (`quarantined_jump`), the headless CLI default, and `build_readme.py --check` sync. Both `.github/workflows/ci.yml` and `fresh_clone_test.sh` run `python main.py --check && python -m pytest -q`.

## License

[MIT License](LICENSE)
