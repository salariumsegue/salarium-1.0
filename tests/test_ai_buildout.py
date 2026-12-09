from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.research.ai_buildout import (
    apply_group_caps,
    membership_on,
    period_returns,
    sic_bucket_map,
    simulate,
    summarize,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs/ai_buildout_research.json").read_text())


def synthetic_prices(seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2019-06-03", "2021-12-31")
    rows = []
    tickers = [f"S{i:02d}" for i in range(16)] + ["SMH", "QQQ", "SPY", "BIL"]
    for index, ticker in enumerate(tickers):
        drift = 0.0001 * (index % 7) if ticker != "BIL" else 0.00005
        vol = 0.02 if ticker != "BIL" else 0.0001
        path = 50.0 * np.cumprod(1.0 + rng.normal(drift, vol, len(dates)))
        for date, price in zip(dates, path):
            rows.append({"date": date, "ticker": ticker, "close": price, "adj_close": price, "volume": 2_000_000})
    return pd.DataFrame(rows)


def synthetic_scores(prices: pd.DataFrame) -> pd.DataFrame:
    frame = prices.loc[prices["ticker"].str.startswith("S"), ["date", "ticker"]].copy()
    rng = np.random.default_rng(3)
    frame["score"] = rng.normal(0, 0.01, len(frame))
    return frame


def synthetic_sic() -> pd.DataFrame:
    buckets = [3674, 3674, 3559, 3572, 3576, 4911, 7374, 3612]
    rows = []
    for i in range(16):
        rows.append({"ticker": f"S{i:02d}", "filing_date": "2019-03-01", "sic": buckets[i % len(buckets)]})
    # S15 joins the theme only in mid-2021.
    rows[-1]["sic"] = 2834
    rows.append({"ticker": "S15", "filing_date": "2021-06-15", "sic": 3674})
    return pd.DataFrame(rows)


def test_config_is_frozen_and_buckets_are_disjoint():
    assert CONFIG["experiment"]["protocol_frozen_before_evaluation"] is True
    mapping = sic_bucket_map(CONFIG["universe"]["buckets"])
    assert mapping[3674] == "semiconductors"
    assert CONFIG["governance"]["live_trading"] is False


def test_membership_uses_only_filings_strictly_before_date():
    mapping = sic_bucket_map(CONFIG["universe"]["buckets"])
    history = synthetic_sic()
    assert "S15" not in membership_on(history, pd.Timestamp("2021-06-15"), mapping)
    assert membership_on(history, pd.Timestamp("2021-06-16"), mapping)["S15"] == "semiconductors"


def test_group_caps_respect_bucket_and_stock_limits():
    weights = {"A": 0.3, "B": 0.3, "C": 0.2, "D": 0.1, "E": 0.1}
    groups = {"A": "x", "B": "x", "C": "y", "D": "z", "E": "z"}
    capped = apply_group_caps(weights, groups, max_group=0.4, max_single=0.35)
    assert sum(capped.values()) == pytest.approx(1.0)
    assert capped["A"] + capped["B"] <= 0.4 + 1e-9
    assert max(capped.values()) <= 0.35 + 1e-9


def test_simulation_runs_and_respects_exposure_rules():
    prices = synthetic_prices()
    variant = CONFIG["comparators"]["variants"][0]
    daily, log = simulate(config=CONFIG, prices=prices, sic_history=synthetic_sic(), variant=variant, model_scores=synthetic_scores(prices))
    assert len(log) == int(np.ceil(len(daily) / CONFIG["portfolio"]["rebalance_sessions"]))
    assert (log["equity_exposure"] <= CONFIG["portfolio"]["baseline_equity_exposure"] + 1e-9).all()
    assert all(len(h.split(",")) == 10 for h in log["holdings"])
    metrics = summarize(daily)
    assert np.isfinite(metrics["sharpe"])


def test_no_lookahead_rebalance_ignores_same_day_prices():
    prices = synthetic_prices()
    variant = CONFIG["comparators"]["variants"][0]
    _, base_log = simulate(config=CONFIG, prices=prices, sic_history=synthetic_sic(), variant=variant, model_scores=synthetic_scores(prices), end_date="2021-03-31")
    target_date = pd.Timestamp(base_log["date"].iloc[5])
    shocked = prices.copy()
    mask = (shocked["date"] == target_date) & (shocked["ticker"] == "S01")
    shocked.loc[mask, ["close", "adj_close"]] *= 5.0
    _, shocked_log = simulate(config=CONFIG, prices=shocked, sic_history=synthetic_sic(), variant=variant, model_scores=synthetic_scores(prices), end_date="2021-03-31")
    assert shocked_log["holdings"].iloc[5] == base_log["holdings"].iloc[5]


def test_momentum_and_equal_weight_variants_run():
    prices = synthetic_prices()
    for variant in CONFIG["comparators"]["variants"][1:]:
        daily, log = simulate(
            config=CONFIG, prices=prices, sic_history=synthetic_sic(), variant=variant,
            model_scores=synthetic_scores(prices), end_date="2021-06-30",
        )
        assert np.isfinite(summarize(daily)["annualized_return"])
        if variant["exposure"] == "full":
            assert (log["equity_exposure"] > 0.99).all()


def test_period_returns_compound_daily_returns():
    daily = pd.DataFrame({"date": pd.bdate_range("2021-01-04", periods=4), "return": [0.0, 0.1, 0.1, 0.0]})
    periods = period_returns(daily, list(daily["date"].iloc[[0, 2]]) + [daily["date"].iloc[3]])
    assert periods.iloc[0] == pytest.approx(0.21)


def test_ai_paper_account_is_allowlisted_and_waits_for_launch():
    from scripts.run_ai_paper_portfolio import awaiting_payload
    from scripts.validate_forward_paper_release_diff import ALLOWED_RELEASE_PATHS

    assert "web/public/data/paper_portfolio_ai.json" in ALLOWED_RELEASE_PATHS
    assert "reports/shadow/paper_ai_state.json" in ALLOWED_RELEASE_PATHS
    config = json.loads((ROOT / "configs/paper_portfolio_ai.json").read_text())
    payload = awaiting_payload(config, "hash", "2026-12-09T00:00:00Z")
    assert payload["status"] == "awaiting_launch"
    assert payload["paper_only"] is True
    assert payload["portfolio"]["experimental"] is True
    assert payload["portfolio"]["observations"] == []
