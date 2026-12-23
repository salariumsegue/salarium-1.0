"""Advance the experimental AI Compute Build-out paper account; never backfill.

Runs after the four governed accounts on the same signal date. It reads the
frozen research protocol, the committed SEC SIC history and fresh Yahoo prices.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.fetch_ai_buildout_data import download_prices
from src.forward_paper import atomic_json_dump, sha256_file
from src.multi_portfolio import advance, rebase, validate_prices
from src.research.ai_buildout import (
    construct_base_weights,
    eligible_scores,
    membership_on,
    sic_bucket_map,
    wide_panels,
)

CONFIG_PATH = ROOT / "configs/paper_portfolio_ai.json"
STATE_PATH = ROOT / "reports/shadow/paper_ai_state.json"
PUBLIC_PATH = ROOT / "web/public/data/paper_portfolio_ai.json"
SOURCE_PATH = ROOT / "web/public/data/forward_paper_snapshot.json"
SIC_PATH = ROOT / "data/ai_buildout/sic_history.csv"


def awaiting_payload(config: dict, config_hash: str, now: str) -> dict:
    return {
        "schema_version": "1.0",
        "status": "awaiting_launch",
        "launch_after": config["launch_after_signal_date"],
        "policy_config": config,
        "config_sha256": config_hash,
        "generated_at": now,
        "signal_date": None,
        "paper_only": True,
        "portfolio": {**config["portfolio"], "status": "awaiting_launch", "observations": []},
        "benchmark": [],
        "message": "The AI Compute Build-out account begins at the first governed close after its launch date. No historical outcomes are backfilled.",
    }


def main() -> int:
    config = json.loads(CONFIG_PATH.read_text())
    protocol = json.loads((ROOT / config["research_protocol"]).read_text())
    if config["paper_only"] is not True or protocol["governance"]["live_trading"]:
        raise ValueError("Invalid paper-only contract")
    config_hash = sha256_file(CONFIG_PATH)
    now = datetime.now(timezone.utc).isoformat()
    old = json.loads(STATE_PATH.read_text()) if STATE_PATH.exists() else None
    if old and old["config_sha256"] != config_hash:
        raise ValueError("Policy configuration changed: explicit new account version required")

    source = json.loads(SOURCE_PATH.read_text())
    date = source["latest_signal_state"]["date"]
    if date <= config["launch_after_signal_date"]:
        if not old:
            payload = awaiting_payload(config, config_hash, now)
            atomic_json_dump(payload, STATE_PATH)
            atomic_json_dump(payload, PUBLIC_PATH)
        return 0
    if old and old["status"] == "awaiting_launch":
        old = None
    if old and old["signal_date"] >= date:
        return 0

    cash = config["cash_proxy"]
    benchmark = config["benchmark"]
    sic_history = pd.read_csv(SIC_PATH)
    bucket_by_sic = sic_bucket_map(protocol["universe"]["buckets"])
    members = membership_on(sic_history, pd.Timestamp(date), bucket_by_sic)
    prior = (old or {}).get("portfolio")
    held = set((prior or {}).get("positions", {}))
    symbols = sorted(set(members) | held | {cash, benchmark})
    start = (pd.Timestamp(date) - timedelta(days=500)).date().isoformat()
    end = (pd.Timestamp(date) + timedelta(days=1)).date().isoformat()
    history = download_prices(symbols, start, end)
    history["date"] = pd.to_datetime(history["date"])
    history = history.loc[history["date"].le(pd.Timestamp(date))]
    from src.data_sources.restore_session import restore_session
    adjusted, raw_close, dollar_volume = wide_panels(restore_session(history))
    if adjusted.index[-1] != pd.Timestamp(date):
        raise ValueError(f"Prices do not reach the signal date {date}")
    position = len(adjusted.index) - 1
    prices = {t: float(adjusted.iloc[position][t]) for t in adjusted.columns if pd.notna(adjusted.iloc[position][t])}
    validate_prices(prices, held | {cash, benchmark})

    sessions = list(adjusted.index)
    due = not prior or sum(s > pd.Timestamp(prior["last_rebalance_date"]) for s in sessions) >= config["rebalance_sessions"]
    weights: dict[str, float] = {}
    ranked = pd.DataFrame()
    if due:
        signal_position = position - int(protocol["signal"]["information_lag_sessions"])
        ranked = eligible_scores(
            adjusted=adjusted,
            raw_close=raw_close,
            dollar_volume=dollar_volume,
            members=members,
            signal_position=signal_position,
            universe_config=protocol["universe"],
            momentum_config=protocol["signal"]["momentum_check"],
            model_scores=None,
            use_model_score=False,
        )
        if len(ranked) < protocol["portfolio"]["top_n"]:
            raise ValueError("Too few eligible AI names to rebalance")
        previous = [a for a in (prior or {}).get("positions", {}) if a != cash]
        weights, diagnostics = construct_base_weights(
            ranked=ranked,
            previous_holdings=previous,
            daily_returns=adjusted.pct_change(fill_method=None),
            signal_date=adjusted.index[signal_position],
            portfolio_config=protocol["portfolio"],
        )
        if diagnostics["optimizer_fallback"]:
            raise ValueError("AI account covariance gate failed")
        validate_prices(prices, set(weights))

    if old:
        prior_quotes = adjusted.loc[pd.Timestamp(old["signal_date"])].to_dict()
        validate_prices(prior_quotes, held | {benchmark})
        prior = rebase(prior, prior_quotes)
    account = advance(
        prior,
        policy=config["portfolio"],
        date=date,
        recorded_at=now,
        prices=prices,
        base_weights=weights,
        source_hash=sha256_file(SOURCE_PATH),
        config_hash=config_hash,
        starting_capital=config["starting_capital"],
        cost_bps=config["transaction_cost_bps"],
        due=due,
    )
    if account["observations"][-1]["rebalance"] and not ranked.empty:
        account["observations"][-1]["rankings"] = ranked.head(25)[["ticker", "bucket", "score"]].to_dict("records")
    units = (old or {}).get(
        "benchmark_units",
        config["starting_capital"] / (1 + config["transaction_cost_bps"] / 10000) / prices[benchmark],
    )
    if old:
        units = old["benchmark"][-1]["nav"] / prior_quotes[benchmark]
    payload = {
        "schema_version": "1.0",
        "status": "active_paper",
        "policy_config": config,
        "config_sha256": config_hash,
        "generated_at": now,
        "signal_date": date,
        "launch_date": account["launch_date"],
        "paper_only": True,
        "starting_capital": config["starting_capital"],
        "transaction_cost_bps": config["transaction_cost_bps"],
        "universe_members": len(members),
        "portfolio": account,
        "benchmark_ticker": benchmark,
        "benchmark_units": units,
        "benchmark": (old or {}).get("benchmark", []) + [{"date": date, "nav": units * prices[benchmark]}],
        "message": "Experimental paper account testing an AI-infrastructure thesis. It does not feed Core or any other account.",
    }
    atomic_json_dump(payload, STATE_PATH)
    atomic_json_dump(payload, PUBLIC_PATH)
    print("Published AI Compute Build-out account for", date)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
