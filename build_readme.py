# build_readme.py - refreshes the generated Results block in README.md from data/results.json
# Usage (project root):  python build_readme.py
import json
import sys
from pathlib import Path

START = "<!-- RESULTS:START -->"
END = "<!-- RESULTS:END -->"
README = Path("README.md")
RESULTS = Path("data") / "results.json"


def pairs(items, n=3):
    return ", ".join("%s %.2f" % (t, v) for t, v in items[:n])


def num(x):
    return "n/a" if x is None else "%.2f" % x


def block(r):
    run = r["run"]
    u = r["universe"]
    v = run.get("versions", {})
    countries = ", ".join("%d %s" % (n, c) for c, n in u["by_country"].items())
    rf_map = run.get("risk_free_rate_by_currency")
    if isinstance(rf_map, dict):
        rf_str = "%.1f%% INR / %.2f%% USD" % (100 * rf_map.get("INR", 0.065), 100 * rf_map.get("USD", 0.0425))
    else:
        rf = run.get("risk_free_rate")
        rf_str = "n/a" if rf is None else "%.1f%%" % (100 * rf)
    out = []
    out.append(
        "Run %s UTC | price history %s to %s | %d of %d symbols with data (%s) | "
        "risk-free rate %s | USD/INR %s (market cap only)"
        % (
            str(run.get("run_utc", ""))[:16].replace("T", " "),
            run.get("hist_start_min"),
            run.get("hist_end_max"),
            run.get("n_ok", 0),
            run.get("n_symbols", 0),
            countries,
            rf_str,
            num(run.get("inr_per_usd")),
        )
    )
    out.append("")
    out.append(
        "Python %s, pandas %s, numpy %s, yfinance %s"
        % (v.get("python"), v.get("pandas"), v.get("numpy"), v.get("yfinance"))
    )
    if run.get("failed"):
        out.append("")
        out.append("No data for: %s" % ", ".join(run["failed"]))
    out.append("")
    out.append("| Metric | Highest 3 | Lowest 3 | Median India | Median US |")
    out.append("|---|---|---|---|---|")
    for key, label in [
        ("CAGR", "3Y CAGR (%)"),
        ("Sharpe", "Sharpe"),
        ("Max_Drawdown", "Max drawdown (%)"),
        ("Ann_Vol", "Annualised volatility (%)"),
    ]:
        d = r[key]
        bc = d["by_country"]
        out.append(
            "| %s | %s | %s | %s | %s |"
            % (
                label,
                pairs(d["highest"]),
                pairs(d["lowest"]),
                num(bc.get("India", {}).get("median")),
                num(bc.get("United States", {}).get("median")),
            )
        )
    out.append("")
    out.append("Values are sorted numerically, so for max drawdown 'highest' means the shallowest.")
    c = r["ChangePct_1d"]
    out.append("")
    out.append(
        "1-day change at run time: %.2f%% to %.2f%% (middle half %.2f%% to %.2f%%). Gainers: %s. Losers: %s."
        % (c["min"], c["max"], c["q25"], c["q75"], pairs(c["gainers"], 3), pairs(c["losers"], 3))
    )
    m = r["market_cap_usd"]
    out.append("")
    out.append(
        "Market cap (USD): total %.0f bn, India %.1f%% of it. Largest: %s."
        % (m["total_bn"], m["india_share_pct"], ", ".join("%s %.0f bn" % (t, x) for t, x in m["largest"]))
    )
    out.append("")
    out.append("| Sector | Stocks | Mean CAGR (%) | Mean Sharpe |")
    out.append("|---|---|---|---|")
    for s in sorted(r["sectors"], key=lambda s: (-s["n"], s["sector"])):
        out.append("| %s | %d | %s | %s |" % (s["sector"], s["n"], num(s["mean_cagr"]), num(s["mean_sharpe"])))
    return "\n".join(out)


def main(check_only: bool = False) -> int:
    if not README.exists() or not RESULTS.exists():
        print("MISSING     README.md or data/results.json (run python make_results.py first)")
        return 1
    with open(README, encoding="utf-8", newline="") as fh:
        text = fh.read()
    if text.count(START) != 1 or text.count(END) != 1:
        print("MISSING     results markers in README.md (expected exactly one START and one END)")
        return 1
    eol = "\r\n" if "\r\n" in text else "\n"
    r = json.loads(RESULTS.read_text(encoding="utf-8"))
    body = block(r).replace("\n", eol)
    head = text[: text.index(START) + len(START)]
    tail = text[text.index(END):]
    new = head + eol + eol + body + eol + eol + tail
    if check_only:
        if new != text:
            print("FAIL        README.md Results block is out of sync with data/results.json")
            return 1
        print("PASS        README.md Results block matches data/results.json")
        return 0
    if new == text:
        print("ALREADY     Results block is up to date")
        return 0
    with open(README, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    print("PATCHED     Results block in README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(check_only="--check" in sys.argv))
