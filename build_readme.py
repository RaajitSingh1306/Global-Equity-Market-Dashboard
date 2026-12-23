"""Refresh the generated Results block in README.md from data/results.json.

Usage (project root):
    python build_readme.py
    python build_readme.py --check
"""
import json
import sys
from pathlib import Path

START = "<!-- RESULTS:START -->"
END = "<!-- RESULTS:END -->"
README = Path("README.md")
RESULTS = Path("data") / "results.json"


def pairs(items, n=3):
    """Format the first n [ticker, value] pairs as a comma-separated string."""
    return ", ".join("%s %.2f" % (ticker, val) for ticker, val in items[:n])


def num(value):
    """Format a number to 2 decimal places, or 'n/a' if None."""
    return "n/a" if value is None else "%.2f" % value


def block(results):
    """Render the Markdown body for the generated README Results section."""
    run = results["run"]
    universe = results["universe"]
    versions = run.get("versions", {})
    countries = ", ".join("%d %s" % (count, country) for country, count in universe["by_country"].items())
    risk_free_map = run.get("risk_free_rate_by_currency")
    if isinstance(risk_free_map, dict):
        risk_free_text = "%.1f%% INR / %.2f%% USD" % (
            100 * risk_free_map.get("INR", 0.065),
            100 * risk_free_map.get("USD", 0.0425),
        )
    else:
        risk_free_rate = run.get("risk_free_rate")
        risk_free_text = "n/a" if risk_free_rate is None else "%.1f%%" % (100 * risk_free_rate)
    lines = []
    lines.append(
        "Run %s UTC | price history %s to %s | %d of %d symbols with data (%s) | "
        "risk-free rate %s | USD/INR %s (market cap only)"
        % (
            str(run.get("run_utc", ""))[:16].replace("T", " "),
            run.get("hist_start_min"),
            run.get("hist_end_max"),
            run.get("n_ok", 0),
            run.get("n_symbols", 0),
            countries,
            risk_free_text,
            num(run.get("inr_per_usd")),
        )
    )
    lines.append("")
    lines.append(
        "Python %s, pandas %s, numpy %s, yfinance %s"
        % (versions.get("python"), versions.get("pandas"), versions.get("numpy"), versions.get("yfinance"))
    )
    if run.get("failed"):
        lines.append("")
        lines.append("No data for: %s" % ", ".join(run["failed"]))
    lines.append("")
    lines.append("| Metric | Highest 3 | Lowest 3 | Median India | Median US |")
    lines.append("|---|---|---|---|---|")
    for key, label in [
        ("CAGR", "3Y CAGR (%)"),
        ("Sharpe", "Sharpe"),
        ("Max_Drawdown", "Max drawdown (%)"),
        ("Ann_Vol", "Annualised volatility (%)"),
    ]:
        metric_data = results[key]
        by_country = metric_data["by_country"]
        lines.append(
            "| %s | %s | %s | %s | %s |"
            % (
                label,
                pairs(metric_data["highest"]),
                pairs(metric_data["lowest"]),
                num(by_country.get("India", {}).get("median")),
                num(by_country.get("United States", {}).get("median")),
            )
        )
    lines.append("")
    lines.append("Values are sorted numerically, so for max drawdown 'highest' means the shallowest.")
    change_1d = results["ChangePct_1d"]
    lines.append("")
    lines.append(
        "1-day change at run time: %.2f%% to %.2f%% (middle half %.2f%% to %.2f%%). Gainers: %s. Losers: %s."
        % (
            change_1d["min"],
            change_1d["max"],
            change_1d["q25"],
            change_1d["q75"],
            pairs(change_1d["gainers"], 3),
            pairs(change_1d["losers"], 3),
        )
    )
    market_cap = results["market_cap_usd"]
    lines.append("")
    lines.append(
        "Market cap (USD): total %.0f bn, India %.1f%% of it. Largest: %s."
        % (
            market_cap["total_bn"],
            market_cap["india_share_pct"],
            ", ".join("%s %.0f bn" % (ticker, cap_bn) for ticker, cap_bn in market_cap["largest"]),
        )
    )
    lines.append("")
    lines.append("| Sector | Stocks | Mean CAGR (%) | Mean Sharpe |")
    lines.append("|---|---|---|---|")
    for sector_row in sorted(results["sectors"], key=lambda row: (-row["n"], row["sector"])):
        lines.append(
            "| %s | %d | %s | %s |"
            % (sector_row["sector"], sector_row["n"], num(sector_row["mean_cagr"]), num(sector_row["mean_sharpe"]))
        )
    return "\n".join(lines)


def main(check_only: bool = False) -> int:
    """Update README.md Results markers from data/results.json, or verify sync when check_only=True."""
    if not README.exists() or not RESULTS.exists():
        print("MISSING     README.md or data/results.json (run python make_results.py first)")
        return 1
    with open(README, encoding="utf-8", newline="") as file_handle:
        text = file_handle.read()
    if text.count(START) != 1 or text.count(END) != 1:
        print("MISSING     results markers in README.md (expected exactly one START and one END)")
        return 1
    eol = "\r\n" if "\r\n" in text else "\n"
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    body = block(results).replace("\n", eol)
    head = text[: text.index(START) + len(START)]
    tail = text[text.index(END):]
    updated_text = head + eol + eol + body + eol + eol + tail
    if check_only:
        if updated_text != text:
            print("FAIL        README.md Results block is out of sync with data/results.json")
            return 1
        print("PASS        README.md Results block matches data/results.json")
        return 0
    if updated_text == text:
        print("ALREADY     Results block is up to date")
        return 0
    with open(README, "w", encoding="utf-8", newline="") as file_handle:
        file_handle.write(updated_text)
    print("UPDATED     Results block in README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(check_only="--check" in sys.argv))
