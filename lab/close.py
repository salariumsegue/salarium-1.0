"""Daily hypothetical continuation. Never writes to any official account."""
import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from scripts.paper_calendar import expected, session
from src.data_sources.paper_close import require_session
from scripts.run_forward_paper_snapshot import (
    build_daily_returns, build_latest_features, construct_base_weights,
    load_canonical_snapshot, load_market_history, load_verified_model,
    normalize_history, score_features, atomic_json_dump,
)

PUBLIC = Path("web/public/data")
OUTPUT = PUBLIC / "continuation.json"


def read(path):
    return json.loads(Path(path).read_text())


def get_feed(now):
    config = read("configs/forward_paper.json")
    universe = load_canonical_snapshot(Path(config["universe"]["manifest"]).resolve()).frame
    symbols = dict(zip(universe.yahoo_symbol.str.upper(), universe.ticker.str.upper()))
    required = {"BIL", "SPY"}
    optional = frozenset(symbols) - required
    symbols.update({t: t for t in required})
    cutoff = pd.Timestamp(expected(now))
    old = read(OUTPUT) if OUTPUT.exists() else None
    base = read(PUBLIC / "continuous.json")["points"][-1]
    last = pd.Timestamp(old["points"][-1]["date"] if old else base["date"])
    start = min(cutoff - pd.Timedelta(days=530), last - pd.Timedelta(days=184))
    raw = load_market_history(provider_name="yahoo", csv_path=None,
                              cache_directory=Path("data/cache/lab"),
                              symbols=tuple(sorted(symbols)), optional_symbols=optional,
                              target_close=str(cutoff.date()),
                              start_date=str(start.date()), end_date=str((cutoff + pd.Timedelta(days=1)).date()))
    history = normalize_history(raw, symbols)
    calendar = pd.DatetimeIndex(history.loc[history.ticker.eq("SPY"), "date"]).sort_values()
    calendar = calendar[calendar <= cutoff]
    require_session(history, calendar, cutoff, required)
    # A missing intermediate session changes the forecast horizon and execution.
    due = [d for d in pd.date_range(last, cutoff) if session(d.date())]
    if last > cutoff or list(calendar[calendar >= last]) != due:
        raise ValueError(f"Incomplete SPY calendar from {last.date()} to {cutoff.date()}")
    counts = history[~history.ticker.isin(required)].groupby("date").ticker.nunique()
    if (counts.reindex(calendar[calendar >= last], fill_value=0) < 475).any():
        raise ValueError("Coverage below 95%")
    if not counts.loc[(counts >= 475) & (counts.index <= cutoff)].index.difference(calendar).empty:
        raise ValueError("SPY session missing")
    bundle, manifest = load_verified_model(Path(config["model"]["bundle"]), Path(config["model"]["manifest"]))
    prices = history.pivot(index="date", columns="ticker", values="adj_close").reindex(calendar)
    returns = build_daily_returns(history).reindex(calendar)
    equities = history[~history.ticker.isin(required)]

    def score(day):
        frame, _ = build_latest_features(equities[equities.date.between(day - pd.Timedelta(days=180), day)],
                                         signal_date=day)
        if len(frame) < 475:
            raise ValueError(f"Insufficient eligible names for {day}")
        return score_features(frame, bundle)
    return config, manifest["model_sha256"], base, old, prices, returns, score


def mark(weights, changes):
    values = {t: w * (1 + float(changes[t])) for t, w in weights.items()}
    if any(not np.isfinite(x) or x <= 0 for x in values.values()):
        raise ValueError("Missing or invalid held price")
    growth = sum(values.values())
    return growth, {t: v / growth for t, v in values.items()}


def executable(target, quotes, held):
    """Unfilled new stock slots stay in BIL. Never assume a held exit price."""
    result = target.copy()
    for ticker in set(target) | set(held):
        price = quotes.get(ticker, np.nan)
        if np.isfinite(price) and price > 0:
            continue
        if ticker in held or ticker == "BIL":
            raise ValueError(f"Invalid execution mark for {ticker}")
        print("Unfilled entry, retained in BIL", ticker)
        result["BIL"] += result.pop(ticker)
    return result


def extend(config, model, base, old, prices, returns, score):
    if old and (old["model"] != model or old["base"] != base):
        raise ValueError("Model or historical base changed")
    points = list(old["points"]) if old else []
    last = points[-1] if points else base
    weights = old["weights"] if old else {"BIL": 1.0}
    calendar = prices.index
    begin = calendar.get_loc(pd.Timestamp(last["date"]))
    for j in range(begin + 1, len(calendar)):
        day = calendar[j]
        gross, weights = mark(weights, returns.loc[day])
        benchmark = float(1 + returns.at[day, "SPY"])
        if not np.isfinite(benchmark) or benchmark <= 0:
            raise ValueError("Missing benchmark price")
        value = last["value"] * gross
        if len(points) % 10 == 0:
            signal = calendar[j-1]
            ranked = score(signal)
            base_weights, _, diagnostics = construct_base_weights(
                scored=ranked, daily_returns=returns.loc[:signal], signal_date=signal,
                previous_holdings=[t for t in weights if t != "BIL"], config=config)
            if diagnostics["optimizer_fallback"]:
                raise ValueError(f"Covariance failed for {signal}")
            target = {t: .75*w for t, w in base_weights.items() if w > 0}
            target["BIL"] = .25
            target = executable(target, prices.loc[day], weights)
            cost = sum(abs(weights.get(t, 0) - target.get(t, 0)) for t in weights.keys() | target.keys())
            value *= 1 - .001 * cost
            weights = target
        last = dict(date=str(day.date()), value=value, benchmark_value=last["benchmark_value"] * benchmark)
        points.append(last)
    return dict(base=base, model=model, points=points, weights=weights,
                kind="hypothetical_frozen_replay", paper=False)


def main():
    now = datetime.now(ZoneInfo("America/New_York"))
    feed = get_feed(now)
    result = extend(*feed)
    print("CLOSE", result["points"][-1], "sessions", len(result["points"]), flush=True)
    if feed[3] != result:
        atomic_json_dump(result, OUTPUT)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("chart_ready=true", file=output)
    from lab.ledger import capture
    capture(feed[4], feed[6], feed[1], now)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("ledger_ready=true", file=output)
    from lab.study import study
    study(feed[4], datetime.now(ZoneInfo("America/New_York")))
    for filename in ("lab.json", "study.json"):
        if read(PUBLIC / filename)["date"] != result["points"][-1]["date"]:
            raise RuntimeError(f"{filename} did not advance to the expected session")
    from lab.sensitivity import review
    review()


if __name__ == "__main__":
    main()
