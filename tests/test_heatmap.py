from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build_readme
from fetch_data import (
    RISK_FREE_RATE_INR,
    RISK_FREE_RATE_USD,
    TRADING_DAYS_YEAR,
    compute_kpis,
    detect_unadjusted_jump,
    risk_free_for_currency,
)
import main as cli_main


def test_simple_return_sharpe_and_per_currency_rf():
    rng = np.random.default_rng(42)
    idx = pd.date_range("2024-01-01", periods=260, freq="B")
    daily_r = rng.normal(0.0007, 0.012, size=len(idx))
    prices = pd.Series(100.0 * np.cumprod(1.0 + daily_r), index=idx)

    k_inr = compute_kpis(prices, currency="INR")
    k_usd = compute_kpis(prices, currency="USD")
    assert k_inr["Sharpe"] is not None and k_usd["Sharpe"] is not None
    # Higher INR risk-free hurdle (6.5% vs 4.25%) must produce strictly lower Sharpe on identical local returns
    assert k_inr["Sharpe"] < k_usd["Sharpe"]

    # Exact formula check against Finance_KPI simple-return Sharpe
    ret = prices.pct_change().dropna()
    expected_usd = round(
        (float(ret.mean()) - RISK_FREE_RATE_USD / TRADING_DAYS_YEAR)
        / float(ret.std(ddof=1))
        * np.sqrt(TRADING_DAYS_YEAR),
        2,
    )
    assert k_usd["Sharpe"] == expected_usd
    assert risk_free_for_currency("INR") == RISK_FREE_RATE_INR
    assert risk_free_for_currency("USD") == RISK_FREE_RATE_USD


def test_short_series_and_corporate_action_jump_guard():
    short = pd.Series(np.linspace(100, 110, 40), index=pd.date_range("2025-01-01", periods=40, freq="B"))
    assert compute_kpis(short)["CAGR"] is None

    # Fake -50% unadjusted split/demerger day triggers quarantine
    split_prices = pd.Series([100.0] * 40 + [50.0] * 40, index=pd.date_range("2025-01-01", periods=80, freq="B"))
    max_jump, quarantined = detect_unadjusted_jump(split_prices)
    assert max_jump > 0.65
    assert quarantined is True


def test_headless_default_in_cli(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])
    args = cli_main.parse_args()
    assert args.open_pbix is False


def test_saved_artifacts_and_readme_sync():
    csv_df = pd.read_csv(ROOT / "data" / "heatmap_data.csv")
    meta = json.loads((ROOT / "data" / "run_meta.json").read_text(encoding="utf-8"))
    results = json.loads((ROOT / "data" / "results.json").read_text(encoding="utf-8"))
    assert len(csv_df) == meta["n_symbols"]
    assert int((csv_df["Status"] == "ok").sum()) == meta["n_ok"]
    assert results["universe"]["n_ok"] == meta["n_ok"]
    assert meta.get("return_basis") == "simple_daily_pct_change"
    assert "INR" in meta.get("risk_free_rate_by_currency", {})
    assert "USD" in meta.get("risk_free_rate_by_currency", {})
    assert build_readme.main(check_only=True) == 0
