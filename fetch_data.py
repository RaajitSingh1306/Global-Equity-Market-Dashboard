"""
fetch_data.py
-------------
Fetches live price snapshots and computes 3-year risk/return KPIs
for a list of Indian (NSE) and US equities via yfinance.

Output: data/heatmap_data.csv
Columns: Ticker, Symbol, Name, Sector, Industry, Country,
         MarketCap, CurrentPrice, ChangePct,
         CAGR, Sharpe, Max_Drawdown, Ann_Vol, Avg_Vol_30d,
         Currency, MarketCapUSD, HistStart, HistEnd, Status
Also writes data/run_meta.json (run time, data date range, versions, FX rate).
"""

from __future__ import annotations

import json
import logging
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DATA_DIR       = Path("data")
OUTPUT_CSV     = DATA_DIR / "heatmap_data.csv"
TICKERS_FILE   = Path("tickers.txt")

HISTORY_PERIOD = "3y"
HISTORY_INTERVAL = "1d"
MIN_TRADING_DAYS = 63        # ~3 months minimum
TRADING_DAYS_YEAR = 252
RISK_FREE_RATE_INR = 0.065   # India 10yr G-Sec proxy (annualised)
RISK_FREE_RATE_USD = 0.0425  # US 10yr Treasury proxy (annualised)
RISK_FREE_BY_CURRENCY = {
    "INR": RISK_FREE_RATE_INR,
    "USD": RISK_FREE_RATE_USD,
}
CORP_ACTION_LOG_JUMP_WARN = 0.25
CORP_ACTION_LOG_JUMP_QUARANTINE = 0.45
VOL_WINDOW = 30              # days for avg volume
FX_TICKER = "INR=X"          # Yahoo: INR per 1 USD

RETRY_ATTEMPTS = 3
RETRY_DELAY    = 2.0         # seconds between retries

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_tickers(path: Path = TICKERS_FILE) -> list[str]:
    """Read ticker symbols from a plain-text file, skipping comments and blanks."""
    with open(path, encoding="utf-8") as file_handle:
        return [
            line.strip()
            for line in file_handle
            if line.strip() and not line.startswith("#")
        ]


def risk_free_for_currency(currency: str | None) -> float:
    """Return the configured annual risk-free rate for the given currency code."""
    return RISK_FREE_BY_CURRENCY.get((currency or "USD").upper(), RISK_FREE_RATE_USD)


def detect_unadjusted_jump(prices: pd.Series) -> tuple[float, bool]:
    """Return (max_abs_daily_log_jump, should_quarantine) to catch unadjusted splits/demergers."""
    clean = prices.dropna()
    if len(clean) < 2 or (clean <= 0).any():
        return 0.0, False
    log_jumps = np.abs(np.log(clean / clean.shift(1)).dropna())
    max_jump = float(log_jumps.max()) if len(log_jumps) else 0.0
    return round(max_jump, 4), bool(max_jump > CORP_ACTION_LOG_JUMP_QUARANTINE)


def compute_kpis(prices: pd.Series, currency: str = "USD", rf_rate: float | None = None) -> dict[str, float | None]:
    """
    Compute CAGR, simple-return Sharpe ratio, Annualised Volatility, and Max Drawdown.

    Aligned with Finance_KPI:
      - Simple daily returns r_t = P_t / P_{t-1} - 1
      - Per-currency annual risk-free rate (6.5% INR, 4.25% USD) unless rf_rate overridden
    """
    prices = prices.dropna()
    if len(prices) < MIN_TRADING_DAYS or (prices <= 0).any():
        return {"CAGR": None, "Sharpe": None, "Max_Drawdown": None, "Ann_Vol": None}

    simple_returns = prices.pct_change().dropna()
    if simple_returns.empty:
        return {"CAGR": None, "Sharpe": None, "Max_Drawdown": None, "Ann_Vol": None}

    # Calendar-year CAGR
    span = prices.index[-1] - prices.index[0]
    years = span.days / 365.25 if hasattr(span, "days") else len(prices) / TRADING_DAYS_YEAR
    if years <= 0:
        return {"CAGR": None, "Sharpe": None, "Max_Drawdown": None, "Ann_Vol": None}
    total_return = float(prices.iloc[-1] / prices.iloc[0])
    cagr = round((total_return ** (1.0 / years) - 1.0) * 100, 2)

    # Annualised Sharpe on simple daily returns (matching Finance_KPI)
    risk_free_rate = risk_free_for_currency(currency) if rf_rate is None else float(rf_rate)
    daily_rf = risk_free_rate / TRADING_DAYS_YEAR
    daily_vol = float(simple_returns.std(ddof=1))
    sharpe = (
        round((float(simple_returns.mean()) - daily_rf) / daily_vol * np.sqrt(TRADING_DAYS_YEAR), 2)
        if daily_vol > 0
        else None
    )

    # Max Drawdown on price levels
    drawdown = (prices - prices.cummax()) / prices.cummax()
    max_drawdown = round(float(drawdown.min()) * 100, 2)

    annualized_vol = round(daily_vol * np.sqrt(TRADING_DAYS_YEAR) * 100, 2)
    return {"CAGR": cagr, "Sharpe": sharpe, "Max_Drawdown": max_drawdown, "Ann_Vol": annualized_vol}


def _fetch_one(symbol: str) -> dict:
    """Fetch snapshot + KPIs for a single ticker with retry logic."""
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            ticker = yf.Ticker(symbol)
            info   = ticker.info or {}

            hist   = ticker.history(period=HISTORY_PERIOD, interval=HISTORY_INTERVAL, auto_adjust=True)
            prices = hist["Close"] if not hist.empty else pd.Series(dtype=float)
            currency = info.get("currency") or ("INR" if symbol.endswith(".NS") else "USD")
            max_log_jump, quarantined = detect_unadjusted_jump(prices)
            if max_log_jump > CORP_ACTION_LOG_JUMP_WARN:
                log.warning("%s – large single-day log move %.3f (quarantine=%s)", symbol, max_log_jump, quarantined)
            kpis   = compute_kpis(prices, currency=currency)

            prev_close = info.get("previousClose") or (float(prices.iloc[-2]) if len(prices) >= 2 else 0)
            current_price = info.get("currentPrice") or info.get("regularMarketPrice") or (float(prices.iloc[-1]) if len(prices) >= 1 else 0)
            change_pct = round((current_price - prev_close) / prev_close * 100, 2) if prev_close else None

            avg_vol: int | None = None
            if "Volume" in hist.columns and len(hist) >= VOL_WINDOW:
                mean_vol = hist["Volume"].tail(VOL_WINDOW).mean()
                if pd.notna(mean_vol):
                    avg_vol = int(mean_vol)

            country_raw = info.get("country") or ("India" if symbol.endswith(".NS") else "United States")
            country = (
                "India" if country_raw in ("India", "IN")
                else "United States" if country_raw in ("United States", "US")
                else country_raw
            )

            return {
                "Ticker":       symbol.replace(".NS", "").replace(".BO", ""),
                "Symbol":       symbol,
                "Name":         info.get("longName") or info.get("shortName") or symbol,
                "Sector":       info.get("sector") or "Unknown",
                "Industry":     info.get("industry") or "Unknown",
                "Country":      country,
                "MarketCap":    info.get("marketCap"),
                "CurrentPrice": round(float(current_price), 2) if current_price else None,
                "ChangePct":    change_pct,
                "CAGR":         kpis["CAGR"],
                "Sharpe":       kpis["Sharpe"],
                "Max_Drawdown": kpis["Max_Drawdown"],
                "Ann_Vol":      kpis["Ann_Vol"],
                "Avg_Vol_30d":  avg_vol,
                "Currency":     currency,
                "MaxLogJump":   max_log_jump,
                "HistStart":    hist.index[0].strftime("%Y-%m-%d") if not hist.empty else None,
                "HistEnd":      hist.index[-1].strftime("%Y-%m-%d") if not hist.empty else None,
                "Status":       "quarantined_jump" if quarantined else ("ok" if (kpis["CAGR"] is not None and current_price) else "no_data"),
            }

        except Exception as exc:  # noqa: BLE001
            if attempt < RETRY_ATTEMPTS:
                log.warning("%s – attempt %d failed (%s). Retrying in %.0fs…",
                            symbol, attempt, exc, RETRY_DELAY)
                time.sleep(RETRY_DELAY)
            else:
                log.error("%s – all %d attempts failed: %s", symbol, RETRY_ATTEMPTS, exc)
                return {
                    "Ticker":   symbol.replace(".NS", "").replace(".BO", ""),
                    "Symbol":   symbol,
                    "Country":  "India" if symbol.endswith(".NS") else "United States",
                    "Currency": "INR" if symbol.endswith(".NS") else "USD",
                    "Status":   "error",
                }


def get_inr_per_usd() -> float:
    """Latest INR per 1 USD from Yahoo (INR=X). Raises if unavailable, so we never
    write Indian market caps (INR) next to US ones (USD) without conversion."""
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            closes = yf.Ticker(FX_TICKER).history(period="5d", interval="1d")["Close"].dropna()
            if len(closes):
                return float(closes.iloc[-1])
        except Exception as exc:  # noqa: BLE001
            log.warning("%s - attempt %d failed (%s)", FX_TICKER, attempt, exc)
        time.sleep(RETRY_DELAY)
    raise RuntimeError("Could not fetch " + FX_TICKER + "; refusing to write mixed-currency market caps.")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch(
    tickers_path: Path = TICKERS_FILE,
    output_path: Path  = OUTPUT_CSV,
) -> pd.DataFrame:
    """
    Run the full data pipeline: load tickers → fetch → compute KPIs → save CSV.

    Parameters
    ----------
    tickers_path : Path
        Path to the tickers list file.
    output_path : Path
        Destination CSV path.

    Returns
    -------
    pd.DataFrame with all computed columns.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tickers = load_tickers(tickers_path)
    log.info("Loaded %d tickers from %s", len(tickers), tickers_path)

    rows = []
    for symbol in tickers:
        log.info("Fetching %-20s …", symbol)
        row = _fetch_one(symbol)
        rows.append(row)
        kpis_summary = (
            f"CAGR={row.get('CAGR')}%  "
            f"Sharpe={row.get('Sharpe')}  "
            f"MaxDD={row.get('Max_Drawdown')}%"
        )
        log.info("  [%s] %s", row.get("Status"), kpis_summary)

    df = pd.DataFrame(rows)
    for col in ("MarketCap", "HistStart", "HistEnd", "Status", "Currency"):
        if col not in df.columns:
            df[col] = None
    inr_per_usd = get_inr_per_usd() if (df["Currency"] == "INR").any() else None
    to_usd = {"USD": 1.0}
    if inr_per_usd:
        to_usd["INR"] = 1.0 / inr_per_usd
    df["MarketCapUSD"] = pd.to_numeric(df["MarketCap"], errors="coerce") * df["Currency"].map(to_usd)
    df.to_csv(output_path, index=False)

    ok_mask = df["Status"].eq("ok")
    if (~ok_mask).any():
        log.warning("No usable data for: %s", ", ".join(df.loc[~ok_mask, "Symbol"].astype(str)))
    jump_warnings = (
        df.loc[pd.to_numeric(df.get("MaxLogJump"), errors="coerce") > CORP_ACTION_LOG_JUMP_WARN, "Symbol"]
        .astype(str)
        .tolist()
        if "MaxLogJump" in df.columns
        else []
    )
    run_meta = {
        "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hist_start_min": None if df["HistStart"].dropna().empty else str(df["HistStart"].dropna().min()),
        "hist_end_max": None if df["HistEnd"].dropna().empty else str(df["HistEnd"].dropna().max()),
        "history_period": HISTORY_PERIOD,
        "return_basis": "simple_daily_pct_change",
        "n_symbols": int(len(df)),
        "n_ok": int(ok_mask.sum()),
        "failed": df.loc[~ok_mask, "Symbol"].astype(str).tolist(),
        "jump_warnings_gt_25pct_log": jump_warnings,
        "inr_per_usd": inr_per_usd,
        "risk_free_rate_by_currency": RISK_FREE_BY_CURRENCY,
        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "yfinance": getattr(yf, "__version__", "unknown"),
        },
    }
    with open(Path(output_path).with_name("run_meta.json"), "w", encoding="utf-8") as file_handle:
        json.dump(run_meta, file_handle, indent=2)
    log.info("Saved %d rows → %s", len(df), output_path)
    return df


# ---------------------------------------------------------------------------
# CLI usage
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = fetch()
    preview_cols = ["Ticker", "Sector", "CAGR", "Sharpe", "Max_Drawdown", "ChangePct"]
    available = [col for col in preview_cols if col in result.columns]
    print("\n── Preview ─────────────────────────────────────────────────")
    print(result[available].to_string(index=False))