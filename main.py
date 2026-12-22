"""
main.py
-------
Pipeline entry point for P4: Global Equity Market Dashboard.

Usage:
    python main.py              # headless default: fetch data + regenerate results.json & README.md
    python main.py --open-pbix  # also open dashboard.pbix in Power BI Desktop
    python main.py --check      # offline check that data/results.json & README.md are in sync
"""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path

import build_readme
from fetch_data import fetch
import make_results

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

PBIX_PATH = Path("dashboard.pbix")


def open_pbix(path: Path) -> None:
    """Open a .pbix file with the OS default handler (Power BI Desktop)."""
    if not path.exists():
        log.warning("dashboard.pbix not found at %s", path.resolve())
        log.warning("Open Power BI manually and load data/heatmap_data.csv")
        return

    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        log.info("Linux detected — open %s manually in Power BI Desktop.", path)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the Global Market Heatmap pipeline."""
    parser = argparse.ArgumentParser(
        description="P4 Global Market Heatmap — headless data & README pipeline"
    )
    parser.add_argument(
        "--open-pbix",
        action="store_true",
        help="Open Power BI Desktop after data fetch (off by default for headless/CI safety).",
    )
    parser.add_argument(
        "--no-pbix",
        action="store_true",
        help="Deprecated no-op flag retained for backwards compatibility (headless is now default).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Offline verification that data/heatmap_data.csv, data/results.json, and README.md match.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the data fetch, results aggregation, and README sync pipeline."""
    args = parse_args()
    if args.check:
        return build_readme.main(check_only=True)

    log.info("=" * 52)
    log.info("  P4: Global Market Heatmap — Data Pipeline")
    log.info("=" * 52)

    log.info("[1/3] Fetching live data and computing KPIs …")
    fetch()

    log.info("[2/3] Recomputing data/results.json …")
    make_results.main()

    log.info("[3/3] Refreshing README.md Results section …")
    exit_code = build_readme.main(check_only=False)
    if exit_code != 0:
        return exit_code

    if args.open_pbix:
        log.info("Opening Power BI dashboard …")
        open_pbix(PBIX_PATH)

    log.info("Pipeline complete. CSV, results.json, and README.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
