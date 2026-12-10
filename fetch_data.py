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
import os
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
RISK_FREE_RATE = 0.065       # India 10yr G-Sec proxy (annualised)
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
    with open(path, encoding="utf-8") as fh:
        return [
            line.strip()
            for line in fh
            if line.strip() and not line.startswith("#")
        ]


def compute_kpis(prices: pd.Series) -> dict[str, float | None]:
    """
    Compute CAGR, Sharpe ratio, and Max Drawdown from a daily Close series.

    Parameters
    ----------
    prices : pd.Series
        Daily closing prices (any index).

    Returns
    -------
    dict with keys CAGR (%), Sharpe, Max_Drawdown (%), Ann_Vol (%).
    All values are rounded floats or None if data is insufficient.
    """
    prices = prices.dropna()
    if len(prices) < MIN_TRADING_DAYS:
        return {"CAGR": None, "Sharpe": None, "Max_Drawdown": None, "Ann_Vol": None}

    log_ret = np.log(prices / prices.shift(1)).dropna()

    # CAGR
    span = prices.index[-1] - prices.index[0]
    years = span.days / 365.25 if hasattr(span, "days") else len(prices) / TRADING_DAYS_YEAR
    total_return = prices.iloc[-1] / prices.iloc[0]
    cagr = round((total_return ** (1.0 / years) - 1.0) * 100, 2)

    # Annualised Sharpe (log-return basis)
    daily_rf = RISK_FREE_RATE / TRADING_DAYS_YEAR
    vol = log_ret.std()
    sharpe = (
        round((log_ret.mean() - daily_rf) / vol * np.sqrt(TRADING_DAYS_YEAR), 2)
        if vol > 0
        else None
    )

    # Max Drawdown
    drawdown = (prices - prices.cummax()) / prices.cummax()
    max_dd   = round(float(drawdown.min()) * 100, 2)

    ann_vol = round(float(vol) * np.sqrt(TRADING_DAYS_YEAR) * 100, 2)
    return {"CAGR": cagr, "Sharpe": sharpe, "Max_Drawdown": max_dd, "Ann_Vol": ann_vol}


def _fetch_one(symbol: str) -> dict:
    """Fetch snapshot + KPIs for a single ticker with retry logic."""
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            ticker = yf.Ticker(symbol)
            info   = ticker.info or {}

            hist   = ticker.history(period=HISTORY_PERIOD, interval=HISTORY_INTERVAL)
            prices = hist["Close"] if not hist.empty else pd.Series(dtype=float)
            kpis   = compute_kpis(prices)

            prev = info.get("previousClose") or (float(prices.iloc[-2]) if len(prices) >= 2 else 0)
            curr = info.get("currentPrice") or info.get("regularMarketPrice") or (float(prices.iloc[-1]) if len(prices) >= 1 else 0)
            chg  = round((curr - prev) / prev * 100, 2) if prev else None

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
                "CurrentPrice": round(float(curr), 2) if curr else None,
                "ChangePct":    chg,
                "CAGR":         kpis["CAGR"],
                "Sharpe":       kpis["Sharpe"],
                "Max_Drawdown": kpis["Max_Drawdown"],
                "Ann_Vol":      kpis["Ann_Vol"],
                "Avg_Vol_30d":  avg_vol,
                "Currency":     info.get("currency") or ("INR" if symbol.endswith(".NS") else "USD"),
                "HistStart":    hist.index[0].strftime("%Y-%m-%d") if not hist.empty else None,
                "HistEnd":      hist.index[-1].strftime("%Y-%m-%d") if not hist.empty else None,
                "Status":       "ok" if (kpis["CAGR"] is not None and curr) else "no_data",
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
        kpis_str = (
            f"CAGR={row.get('CAGR')}%  "
            f"Sharpe={row.get('Sharpe')}  "
            f"MaxDD={row.get('Max_Drawdown')}%"
        )
        log.info("  [%s] %s", row.get("Status"), kpis_str)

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

    ok = df["Status"].eq("ok")
    if (~ok).any():
        log.warning("No usable data for: %s", ", ".join(df.loc[~ok, "Symbol"].astype(str)))
    meta = {
        "run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hist_start_min": None if df["HistStart"].dropna().empty else str(df["HistStart"].dropna().min()),
        "hist_end_max": None if df["HistEnd"].dropna().empty else str(df["HistEnd"].dropna().max()),
        "history_period": HISTORY_PERIOD,
        "n_symbols": int(len(df)),
        "n_ok": int(ok.sum()),
        "failed": df.loc[~ok, "Symbol"].astype(str).tolist(),
        "inr_per_usd": inr_per_usd,
        "risk_free_rate": RISK_FREE_RATE,
        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "yfinance": getattr(yf, "__version__", "unknown"),
        },
    }
    with open(Path(output_path).with_name("run_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    log.info("Saved %d rows → %s", len(df), output_path)
    return df


# ---------------------------------------------------------------------------
# CLI usage
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    result = fetch()
    preview_cols = ["Ticker", "Sector", "CAGR", "Sharpe", "Max_Drawdown", "ChangePct"]
    available = [c for c in preview_cols if c in result.columns]
    print("\n── Preview ─────────────────────────────────────────────────")
    print(result[available].to_string(index=False))