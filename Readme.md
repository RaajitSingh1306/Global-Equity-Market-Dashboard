# Global Market Heatmap

Risk-return monitor for a hand-picked set of large-cap Indian (NSE) and US stocks. It pulls prices from Yahoo Finance, computes four risk/return metrics per stock over a 3-year window, and shows them in a Streamlit dashboard (treemap, scatter, sector bars, movers, table).

Educational project, not investment advice. The results describe only the stocks in `tickers.txt` over the stated window, not the Indian or US market.

## Results (generated)

<!-- RESULTS:START -->

Run 2026-11-29 10:22 UTC | price history 2023-11-28 to 2026-11-27 | 37 of 37 symbols with data (24 India, 13 United States) | risk-free rate 6.5% | USD/INR 92.99 (market cap only)

Python 3.15.2, pandas 3.1.1, numpy 2.5.5, yfinance 1.8.0

| Metric | Highest 3 | Lowest 3 | Median India | Median US |
|---|---|---|---|---|
| 3Y CAGR (%) | NVDA 46.73, GS 37.07, JPM 30.90 | TCS -6.58, ITC -6.57, INFY -3.96 | 10.37 | 23.29 |
| Sharpe | JPM 0.87, JNJ 0.86, GS 0.83 | ITC -0.68, TCS -0.55, HINDUNILVR -0.49 | 0.14 | 0.53 |
| Max drawdown (%) | JNJ -14.45, JSWSTEEL -14.95, ICICIBANK -18.37 | TSLA -53.77, TCS -53.39, INFY -48.17 | -30.62 | -31.03 |
| Annualised volatility (%) | TSLA 58.12, NVDA 50.76, META 38.80 | JNJ 18.87, SUNPHARMA 19.72, ITC 19.75 | 24.47 | 26.45 |

Values are sorted numerically, so for max drawdown 'highest' means the shallowest.

1-day change at run time: -3.36% to 5.22% (middle half -1.12% to 0.71%). Gainers: TSLA 5.22, META 3.13, JPM 1.96. Losers: BAJAJ-AUTO -3.36, HCLTECH -3.03, INFY -2.68.

Market cap (USD): total 23743 bn, India 5.7% of it. Largest: AAPL 5210 bn, MSFT 3660 bn, NVDA 3634 bn.

| Sector | Stocks | Mean CAGR (%) | Mean Sharpe |
|---|---|---|---|
| Financial Services | 8 | 20.91 | 0.50 |
| Technology | 8 | 12.04 | 0.07 |
| Healthcare | 5 | 12.71 | 0.28 |
| Energy | 4 | 13.37 | 0.25 |
| Consumer Cyclical | 3 | 16.77 | 0.29 |
| Consumer Defensive | 3 | -2.14 | -0.43 |
| Basic Materials | 2 | 15.50 | 0.31 |
| Communication Services | 2 | 24.89 | 0.46 |
| Utilities | 2 | 11.21 | 0.17 |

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
| Sharpe | (mean daily log return - Rf / 252) / std(daily log return) * sqrt(252) |
| Annualised volatility | std(daily log return) * sqrt(252) |
| Max drawdown | minimum over time of (close / running maximum close - 1) |
| Avg volume (30d) | mean volume of the last 30 trading bars |
| 1-day change | (current price - previous close) / previous close, from the quote snapshot at run time |

Rf is one constant (its value is in the Results header), applied to both markets. A stock needs at least 63 daily bars, otherwise its metrics are left blank. Prices are the `Close` column returned by `yfinance` with default arguments.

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
- **Silent failures:** a failed or empty ticker used to disappear. Every row now has a Status (`ok`, `no_data`, `error`) and the run logs which symbols had no data.
- **Demerger:** Tata Motors demerged (around 2025-10-14). Yahoo's history for its new symbol (`TMPV.NS`) is not adjusted for that, so the demerger date appeared as a huge one-day crash and distorted every metric. The symbol is excluded in `tickers.txt`, with the reason.

## Limitations

- Hand-picked large caps of today: survivorship and selection bias. Not a market sample.
- One risk-free rate for both markets. The intent is an Indian 10-year government bond yield; the value is an assumption, not sourced from data in this repo. For US stocks it overstates the hurdle and lowers their Sharpe.
- Local-currency returns, no FX adjustment.
- Yahoo data can contain unadjusted corporate actions (see the demerger above). Large one-day moves should be checked, not trusted.
- Snapshot, not live: values are as of the run, and there is no scheduled refresh.
- A 3-year window only, with no out-of-sample or statistical testing.

## Run it

```bash
git clone https://github.com/RaajitSingh1306/Global-Equity-Market-Dashboard.git
cd Global-Equity-Market-Dashboard
python -m venv venv
# Linux / macOS: source venv/bin/activate | Windows (PowerShell): .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py --no-pbix        # fetch data -> data/heatmap_data.csv, data/run_meta.json
python make_results.py          # -> data/results.json
python build_readme.py          # refresh the Results section of this file
streamlit run dashboard_streamlit.py
```

With uv, prefix each command with `uv run`. Without `--no-pbix`, `python main.py` also tries to open `dashboard.pbix` on Windows and macOS. The versions used for the run are in the Results header; the dashboard was tested with streamlit 1.67.0 and plotly 7.2.0.

## Files

| File | Purpose |
|---|---|
| `tickers.txt` | Symbols to fetch (`.NS` = NSE); excluded symbols are commented with the reason |
| `main.py` | Pipeline entry point (`--no-pbix` skips opening Power BI) |
| `fetch_data.py` | Fetch, metrics, USD conversion, CSV and run metadata |
| `dashboard_streamlit.py` | Streamlit dashboard |
| `make_results.py` | Computes `data/results.json` from the CSV and run metadata |
| `build_readme.py` | Writes the Results section of this file from `data/results.json` |
| `dashboard.pbix` | Power BI starter file (one matrix) |
| `data/` | `heatmap_data.csv`, `run_meta.json`, `results.json` from the latest run |
