# make_results.py - computes every README number from data/heatmap_data.csv + data/run_meta.json
# Usage (project root):  python make_results.py   -> writes data/results.json and prints a summary
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("data")


def r2(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 2)


def ranked(df, col, n=5, ascending=False):
    d = df.dropna(subset=[col]).sort_values(col, ascending=ascending).head(n)
    return [[row["Ticker"], r2(row[col])] for _, row in d.iterrows()]


def main():
    df = pd.read_csv(DATA / "heatmap_data.csv")
    meta = json.loads((DATA / "run_meta.json").read_text(encoding="utf-8"))
    ok = df[df["Status"] == "ok"].copy()
    if len(df) != meta.get("n_symbols") or len(ok) != meta.get("n_ok"):
        print("WARNING: csv rows / ok rows do not match run_meta.json - rerun main.py")

    res = {"run": meta}
    res["universe"] = {
        "n_ok": int(len(ok)),
        "by_country": {k: int(v) for k, v in ok["Country"].value_counts().items()},
        "n_sectors": int(ok["Sector"].nunique()),
        "sector_sizes": {k: int(v) for k, v in ok["Sector"].value_counts().items()},
    }
    for col in ("CAGR", "Sharpe", "Max_Drawdown", "Ann_Vol"):
        res[col] = {
            "highest": ranked(ok, col, 5, False),
            "lowest": ranked(ok, col, 5, True),
            "median_all": r2(ok[col].median()),
            "by_country": {
                c: {"n": int(g[col].notna().sum()), "mean": r2(g[col].mean()), "median": r2(g[col].median())}
                for c, g in ok.groupby("Country")
            },
        }
    res["ChangePct_1d"] = {
        "gainers": ranked(ok, "ChangePct", 5, False),
        "losers": ranked(ok, "ChangePct", 5, True),
        "min": r2(ok["ChangePct"].min()),
        "max": r2(ok["ChangePct"].max()),
        "q25": r2(ok["ChangePct"].quantile(0.25)),
        "q75": r2(ok["ChangePct"].quantile(0.75)),
    }
    cap = pd.to_numeric(ok["MarketCapUSD"], errors="coerce")
    res["market_cap_usd"] = {
        "total_bn": r2(cap.sum() / 1e9),
        "india_share_pct": r2(100 * cap[ok["Country"] == "India"].sum() / cap.sum()),
        "largest": [[t, r2(v / 1e9)] for t, v in ok.assign(cap=cap).nlargest(3, "cap")[["Ticker", "cap"]].values],
    }
    res["sectors"] = [
        {"sector": s, "n": int(len(g)), "mean_cagr": r2(g["CAGR"].mean()), "mean_sharpe": r2(g["Sharpe"].mean())}
        for s, g in ok.groupby("Sector")
    ]
    with open(DATA / "results.json", "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)

    print("run:", meta.get("run_utc"), "| history", meta.get("hist_start_min"), "to", meta.get("hist_end_max"))
    print("universe:", res["universe"]["n_ok"], res["universe"]["by_country"], "| sectors:", res["universe"]["n_sectors"])
    for col in ("CAGR", "Sharpe", "Max_Drawdown", "Ann_Vol"):
        print(col, "highest", res[col]["highest"][:4], "| lowest", res[col]["lowest"][:3])
        print("   by country", res[col]["by_country"])
    print("1d:", res["ChangePct_1d"]["min"], "to", res["ChangePct_1d"]["max"], "| iqr", res["ChangePct_1d"]["q25"], res["ChangePct_1d"]["q75"])
    print("market cap USD bn:", res["market_cap_usd"])
    print("sector sizes:", res["universe"]["sector_sizes"])
    print("wrote data/results.json")


if __name__ == "__main__":
    main()
