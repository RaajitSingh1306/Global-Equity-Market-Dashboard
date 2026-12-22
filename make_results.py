"""Compute every README summary metric from data/heatmap_data.csv and data/run_meta.json.

Usage (project root):
    python make_results.py   # writes data/results.json and prints a summary
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data")


def r2(value):
    """Round a numeric value to 2 decimal places, returning None for missing/NaN."""
    return None if value is None or (isinstance(value, float) and np.isnan(value)) else round(float(value), 2)


def ranked(df, col, n=5, ascending=False):
    """Return the top n [Ticker, value] pairs sorted by col."""
    top_df = df.dropna(subset=[col]).sort_values(col, ascending=ascending).head(n)
    return [[row["Ticker"], r2(row[col])] for _, row in top_df.iterrows()]


def main():
    """Aggregate KPIs from heatmap_data.csv and run_meta.json into data/results.json."""
    df = pd.read_csv(DATA / "heatmap_data.csv")
    run_meta = json.loads((DATA / "run_meta.json").read_text(encoding="utf-8"))
    ok_df = df[df["Status"] == "ok"].copy()
    if len(df) != run_meta.get("n_symbols") or len(ok_df) != run_meta.get("n_ok"):
        print("WARNING: csv rows / ok rows do not match run_meta.json - rerun main.py")

    results = {"run": run_meta}
    results["universe"] = {
        "n_ok": int(len(ok_df)),
        "by_country": {country: int(count) for country, count in ok_df["Country"].value_counts().items()},
        "n_sectors": int(ok_df["Sector"].nunique()),
        "sector_sizes": {sector: int(count) for sector, count in ok_df["Sector"].value_counts().items()},
    }
    for col in ("CAGR", "Sharpe", "Max_Drawdown", "Ann_Vol"):
        results[col] = {
            "highest": ranked(ok_df, col, 5, False),
            "lowest": ranked(ok_df, col, 5, True),
            "median_all": r2(ok_df[col].median()),
            "by_country": {
                country: {
                    "n": int(group[col].notna().sum()),
                    "mean": r2(group[col].mean()),
                    "median": r2(group[col].median()),
                }
                for country, group in ok_df.groupby("Country")
            },
        }
    results["ChangePct_1d"] = {
        "gainers": ranked(ok_df, "ChangePct", 5, False),
        "losers": ranked(ok_df, "ChangePct", 5, True),
        "min": r2(ok_df["ChangePct"].min()),
        "max": r2(ok_df["ChangePct"].max()),
        "q25": r2(ok_df["ChangePct"].quantile(0.25)),
        "q75": r2(ok_df["ChangePct"].quantile(0.75)),
    }
    market_cap_usd = pd.to_numeric(ok_df["MarketCapUSD"], errors="coerce")
    results["market_cap_usd"] = {
        "total_bn": r2(market_cap_usd.sum() / 1e9),
        "india_share_pct": r2(100 * market_cap_usd[ok_df["Country"] == "India"].sum() / market_cap_usd.sum()),
        "largest": [
            [ticker, r2(val / 1e9)]
            for ticker, val in ok_df.assign(cap=market_cap_usd).nlargest(3, "cap")[["Ticker", "cap"]].values
        ],
    }
    results["sectors"] = [
        {"sector": sector, "n": int(len(group)), "mean_cagr": r2(group["CAGR"].mean()), "mean_sharpe": r2(group["Sharpe"].mean())}
        for sector, group in ok_df.groupby("Sector")
    ]
    with open(DATA / "results.json", "w", encoding="utf-8") as file_handle:
        json.dump(results, file_handle, indent=2)

    print("run:", run_meta.get("run_utc"), "| history", run_meta.get("hist_start_min"), "to", run_meta.get("hist_end_max"))
    print("universe:", results["universe"]["n_ok"], results["universe"]["by_country"], "| sectors:", results["universe"]["n_sectors"])
    for col in ("CAGR", "Sharpe", "Max_Drawdown", "Ann_Vol"):
        print(col, "highest", results[col]["highest"][:4], "| lowest", results[col]["lowest"][:3])
        print("   by country", results[col]["by_country"])
    print("1d:", results["ChangePct_1d"]["min"], "to", results["ChangePct_1d"]["max"], "| iqr", results["ChangePct_1d"]["q25"], results["ChangePct_1d"]["q75"])
    print("market cap USD bn:", results["market_cap_usd"])
    print("sector sizes:", results["universe"]["sector_sizes"])
    print("wrote data/results.json")


if __name__ == "__main__":
    main()
