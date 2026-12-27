"""Publish the data behind the site's visitor tools.

Three pages read what this writes to ``web/public/data/visitor``:

* Test a ticker: every Liquid-500 stock's current rank, its signal values and
  how earlier forecasts for it turned out.
* Strategy builder: a weekly grid of model ranks and forward returns that the
  browser replays with the visitor's own settings.
* Forecast challenge: recent closes and the model's daily top 10, used to
  settle visitor picks against the model.

Two kinds of forecast feed these files, and they are kept apart:

``walkforward``
    Out-of-sample scores from a yearly walk-forward refit (the same features,
    clipping and RandomForest settings as the frozen model, trained only on data
    before each test year, with a 20-session purge). It covers 2021 up to the
    frozen model's training end. It is recomputed only with
    ``--rebuild-walkforward`` and is stored on the weekly grid.
``frozen``
    Scores from the frozen Core model for every session after its training
    end. They go into an append-only ledger: rows already written are never
    changed. Only the latest eligible session is marked live on a Yahoo run.
    Earlier newly recovered sessions are marked backfill.

This script reads the frozen model and never writes to it, to the paper
accounts, to Core's configuration or to any study ledger.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtesting.walkforward_rank_backtest import split_train_test_by_year  # noqa: E402
from src.data_sources.market_data import CsvMarketDataProvider, MarketDataRequest  # noqa: E402
from scripts.paper_calendar import expected as expected_session  # noqa: E402
from src.data_sources.paper_close import fetch_close, require_session  # noqa: E402
from src.data_sources.yahoo_market_data import YahooMarketDataProvider  # noqa: E402
from src.features.liquid500_features import (  # noqa: E402
    add_cross_sectional_relative_strength,
    build_security_features,
)
from src.forward_paper import load_verified_model, normalize_history, score_features  # noqa: E402
from src.research.feature_policy import CORE_TECHNICAL_FEATURES  # noqa: E402
from src.universe.canonical_snapshot import load_canonical_snapshot  # noqa: E402

HORIZON = 20
GRID_STEP = 5
GRID_START = "2021-01-04"
BENCHMARK = "SPY"
FEATURE_LOWER_QUANTILE = 0.005
FEATURE_UPPER_QUANTILE = 0.995
TARGET_LOWER_QUANTILE = 0.01
TARGET_UPPER_QUANTILE = 0.99
LIVE_WINDOW_DAYS = 4
CHALLENGE_SESSIONS = 90
PANEL_TOP = 60
SCHEMA = "1.0"

FEATURE_LABELS = {
    "return_1d": "1-day return",
    "volume_change_1d": "1-day volume change",
    "high_low_spread": "Daily high-low range",
    "open_close_spread": "Open-to-close move",
    "momentum_5d": "5-day momentum",
    "momentum_20d": "20-day momentum",
    "volatility_20d": "20-day volatility",
    "price_vs_ma20": "Price vs 20-day average",
    "price_vs_ma50": "Price vs 50-day average",
    "rsi_14d": "14-day RSI",
    "relative_strength": "Momentum vs universe",
}


def repository_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def finite(value: Any, digits: int = 6) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return round(number, digits)


def write_json(payload: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Preserve the original publication time when an export is identical.
    if path.is_file() and isinstance(payload, dict) and "generated_at_utc" in payload:
        try:
            old = json.loads(path.read_bytes())
        except json.JSONDecodeError:
            old = None
        if isinstance(old, dict) and old.get("generated_at_utc"):
            if old == dict(payload, generated_at_utc=old["generated_at_utc"]):
                return
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    temporary.replace(path)


def ticker_file_name(ticker: str) -> str:
    return "".join(ch if ch.isalnum() else "-" for ch in ticker.upper()) + ".json"


def session_calendar(history: pd.DataFrame, expected: int, coverage: float = 0.9) -> pd.DatetimeIndex:
    """Dates on which at least ``coverage`` of the universe has a close."""
    counts = history.groupby("date")["ticker"].nunique()
    passing = counts.loc[counts.ge(math.ceil(expected * coverage))].index
    return pd.DatetimeIndex(sorted(passing))


def weekly_grid(sessions: pd.DatetimeIndex, start: str = GRID_START, step: int = GRID_STEP) -> pd.DatetimeIndex:
    """Every ``step``-th session from the first session on or after ``start``."""
    eligible = sessions[sessions >= pd.Timestamp(start)]
    return pd.DatetimeIndex(eligible[::step])


def build_feature_panel(history: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    keep = ["date", "ticker", "adj_close", "close", *[c for c in CORE_TECHNICAL_FEATURES if c != "relative_strength"]]
    for ticker, rows in history.groupby("ticker", sort=True):
        if len(rows) < 60:
            continue
        features = build_security_features(rows, ticker=str(ticker))
        frames.append(features[[c for c in keep if c in features.columns]])
    panel = pd.concat(frames, ignore_index=True)
    panel["date"] = pd.to_datetime(panel["date"]).dt.normalize()
    panel = add_cross_sectional_relative_strength(panel)
    for column in CORE_TECHNICAL_FEATURES:
        panel[column] = pd.to_numeric(panel[column], errors="coerce")
    panel = panel.replace([np.inf, -np.inf], np.nan)
    return panel.sort_values(["date", "ticker"]).reset_index(drop=True)


def forward_returns(prices: pd.DataFrame, sessions: pd.DatetimeIndex, steps: int) -> pd.DataFrame:
    """Return from each session's close to the close ``steps`` sessions later."""
    aligned = prices.reindex(sessions)
    return aligned.shift(-steps) / aligned - 1.0


def rank_frame(scores: pd.DataFrame) -> pd.DataFrame:
    result = scores.sort_values(["date", "score", "ticker"], ascending=[True, False, True]).copy()
    result["rank"] = result.groupby("date").cumcount() + 1
    result["count"] = result.groupby("date")["ticker"].transform("size")
    return result


def run_walkforward(
    panel: pd.DataFrame,
    *,
    fwd20: pd.DataFrame,
    grid: pd.DatetimeIndex,
    training_end: pd.Timestamp,
    estimators: int,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    features = list(CORE_TECHNICAL_FEATURES)
    target = fwd20.stack().rename("target").reset_index()
    target.columns = ["date", "ticker", "target"]
    data = panel.dropna(subset=features).merge(target, on=["date", "ticker"], how="left")
    data = data.loc[data["date"].le(training_end)].copy()
    first_year = int(pd.Timestamp(GRID_START).year)
    years = sorted(int(y) for y in data["date"].dt.year.unique() if y >= first_year)
    grid_set = set(grid)
    scored: list[pd.DataFrame] = []
    metadata: list[dict[str, Any]] = []
    for year in years:
        train, test = split_train_test_by_year(df=data, test_year=year, purge_sessions=HORIZON)
        train = train.dropna(subset=["target"])
        test = test.loc[test["date"].isin(grid_set)]
        if train.empty or test.empty:
            continue
        lower = train[features].quantile(FEATURE_LOWER_QUANTILE)
        upper = train[features].quantile(FEATURE_UPPER_QUANTILE)
        y = train["target"].clip(
            lower=train["target"].quantile(TARGET_LOWER_QUANTILE),
            upper=train["target"].quantile(TARGET_UPPER_QUANTILE),
        )
        model = RandomForestRegressor(
            n_estimators=estimators,
            random_state=42,
            n_jobs=-1,
            max_depth=6,
            min_samples_leaf=100,
            max_features=0.70,
            bootstrap=True,
        )
        model.fit(train[features].clip(lower=lower, upper=upper, axis="columns"), y)
        frame = test[["date", "ticker"]].copy()
        frame["score"] = model.predict(test[features].clip(lower=lower, upper=upper, axis="columns"))
        scored.append(frame)
        metadata.append(
            {
                "test_year": year,
                "training_rows": int(len(train)),
                "training_end": train["date"].max().date().isoformat(),
                "test_dates": int(frame["date"].nunique()),
            }
        )
        print(f"Walk-forward {year}: trained on {len(train):,} rows, scored {frame['date'].nunique()} grid dates")
    return pd.concat(scored, ignore_index=True), metadata


def load_csv_gz(path: Path) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    frame = pd.read_csv(path)
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"]).dt.normalize()
    return frame


def write_csv_gz(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = frame.copy()
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    temporary = path.with_suffix(".tmp")
    with gzip.GzipFile(temporary, "wb", mtime=0) as handle:
        handle.write(out.to_csv(index=False).encode("utf-8"))
    temporary.replace(path)


def append_frozen_ledger(
    ledger: pd.DataFrame,
    *,
    panel: pd.DataFrame,
    sessions: pd.DatetimeIndex,
    bundle: dict[str, Any],
    training_end: pd.Timestamp,
    now: datetime,
) -> pd.DataFrame:
    done = set(pd.to_datetime(ledger["date"]).dt.normalize()) if not ledger.empty else set()
    todo = [d for d in sessions if d > training_end and d not in done]
    rows: list[pd.DataFrame] = []
    features = list(CORE_TECHNICAL_FEATURES)
    today = pd.Timestamp(now.date())
    for date in todo:
        cross = panel.loc[panel["date"].eq(date)].dropna(subset=features)
        if cross.empty:
            continue
        scored = score_features(cross[["date", "ticker", *features]].reset_index(drop=True), bundle)
        frame = scored[["date", "ticker", "score", "rank"]].copy()
        frame["score"] = frame["score"].round(8)
        frame["mode"] = "live" if (today - date).days <= LIVE_WINDOW_DAYS else "backfill"
        frame["recorded_at"] = now.isoformat(timespec="seconds")
        rows.append(frame)
    if not rows:
        return ledger
    added = pd.concat(rows, ignore_index=True)
    print(f"Frozen ledger: appended {added['date'].nunique()} sessions")
    return pd.concat([ledger, added], ignore_index=True) if not ledger.empty else added


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--config", default="configs/forward_paper.json")
    parser.add_argument("--provider", choices=["yahoo", "csv"], default="yahoo")
    parser.add_argument("--market-data", default=None, help="CSV of date,ticker,open,high,low,close,volume,adj_close")
    parser.add_argument("--start", default="2017-06-01")
    parser.add_argument("--cache", default="data/cache/visitor/yahoo")
    parser.add_argument("--state", default="reports/visitor")
    parser.add_argument("--out", default="web/public/data/visitor")
    parser.add_argument("--estimators", type=int, default=100)
    parser.add_argument("--rebuild-walkforward", action="store_true")
    parser.add_argument("--coverage", type=float, default=0.8, help="Share of the universe a historical session needs")
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    config = json.loads(repository_path(args.config).read_text(encoding="utf-8"))
    snapshot = load_canonical_snapshot(repository_path(config["universe"]["manifest"]))
    universe = snapshot.frame.copy()
    names = dict(zip(universe["ticker"].str.upper(), universe["company_name"].astype(str)))
    symbol_to_ticker = {str(r.yahoo_symbol).upper(): str(r.ticker).upper() for r in universe.itertuples(index=False)}
    symbol_to_ticker.update({t: t for t in universe["ticker"].str.upper()})
    symbol_to_ticker[BENCHMARK] = BENCHMARK
    symbols = tuple(sorted(set(universe["yahoo_symbol"].astype(str).str.upper()) | {BENCHMARK}))
    expected = len(universe)

    target = expected_session(now) if args.provider == "yahoo" else None
    end = ((pd.Timestamp(target) if target else now) + timedelta(days=1)).date().isoformat()
    request = MarketDataRequest.create(symbols, args.start, end)
    if args.provider == "csv":
        if not args.market_data:
            raise SystemExit("--market-data is required with --provider csv")
        provider = CsvMarketDataProvider(repository_path(args.market_data))
    else:
        provider = YahooMarketDataProvider(
            cache_directory=repository_path(args.cache),
            batch_size=50,
            retries=3,
            retry_delay_seconds=2.0,
            optional_symbols=frozenset(symbols) - {BENCHMARK},
        )
    raw = fetch_close(provider, request, target) if target else provider.fetch(request)
    history = normalize_history(raw, symbol_to_ticker)
    stocks = history.loc[history["ticker"].ne(BENCHMARK)].copy()
    sessions = session_calendar(stocks, expected, args.coverage)
    if target:
        require_session(history, sessions, target, {BENCHMARK})
    if len(sessions) < 300:
        raise RuntimeError(f"Only {len(sessions)} complete sessions; refusing to publish.")
    latest_names = int(stocks.loc[stocks["date"].eq(sessions[-1]), "ticker"].nunique())
    if args.provider == "yahoo" and latest_names < math.ceil(expected * 0.95):
        raise RuntimeError(f"Latest close {sessions[-1].date()} covers {latest_names}/{expected} stocks; need 95%.")
    grid = weekly_grid(sessions)
    print(f"Sessions {sessions[0].date()}..{sessions[-1].date()}, grid {len(grid)} dates")

    panel = build_feature_panel(stocks)
    panel = panel.loc[panel["date"].isin(sessions)]
    adj = stocks.pivot(index="date", columns="ticker", values="adj_close").apply(pd.to_numeric, errors="coerce")
    adj = adj.reindex(sessions)
    fwd20 = forward_returns(adj, sessions, HORIZON)
    spy = history.loc[history["ticker"].eq(BENCHMARK)].set_index("date")["adj_close"].astype(float).reindex(sessions)

    bundle, manifest = load_verified_model(
        repository_path(config["model"]["bundle"]), repository_path(config["model"]["manifest"])
    )
    training_end = pd.Timestamp(manifest["training_end"]).normalize()

    state = repository_path(args.state)
    wf_path = state / "walkforward_scores.csv.gz"
    wf_meta_path = state / "walkforward_manifest.json"
    walkforward = load_csv_gz(wf_path)
    if args.rebuild_walkforward or walkforward.empty:
        walkforward, metadata = run_walkforward(
            panel, fwd20=fwd20, grid=grid, training_end=training_end, estimators=args.estimators
        )
        walkforward["score"] = walkforward["score"].round(8)
        write_csv_gz(walkforward, wf_path)
        wf_meta_path.write_text(
            json.dumps(
                {
                    "schema_version": SCHEMA,
                    "created_at_utc": now.isoformat(timespec="seconds"),
                    "method": "Yearly expanding-window refit, 20-session purge, frozen-model features and RandomForest settings",
                    "estimators": args.estimators,
                    "frozen_model_training_end": training_end.date().isoformat(),
                    "years": metadata,
                    "rows": int(len(walkforward)),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    ledger_path = state / "frozen_forecasts.csv.gz"
    ledger = load_csv_gz(ledger_path)
    prior = len(ledger)
    ledger = append_frozen_ledger(
        ledger, panel=panel, sessions=sessions, bundle=bundle, training_end=training_end, now=now
    )
    if target:
        if ledger.date.max() != pd.Timestamp(target):
            raise RuntimeError("Frozen ledger does not end at the expected close")
        # Only newly appended rows before the latest session are retrospective.
        ledger.loc[(ledger.index >= prior) & ledger.date.lt(pd.Timestamp(target)), "mode"] = "backfill"
    if len(ledger) > prior:
        write_csv_gz(ledger, ledger_path)

    # One table of grid forecasts: walk-forward up to the training end, frozen after.
    wf = walkforward.loc[walkforward["date"].le(training_end), ["date", "ticker", "score"]].assign(segment="w")
    fz = ledger.loc[ledger["date"].isin(set(grid)), ["date", "ticker", "score"]].assign(segment="f")
    forecasts = rank_frame(pd.concat([wf, fz], ignore_index=True))

    out = repository_path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    latest_date = sessions[-1]
    write_latest(out, ledger=ledger, panel=panel, latest_date=latest_date, names=names, bundle=bundle, manifest=manifest, now=now)
    write_tickers(out, forecasts=forecasts, fwd20=fwd20, ledger=ledger, names=names, now=now)
    write_panel(out, forecasts=forecasts, adj=adj, spy=spy, grid=grid, training_end=training_end, now=now)
    write_challenge(out, ledger=ledger, history=history, sessions=sessions, names=names, now=now)
    print("Visitor tools data written to", out)
    return 0


def provenance(now: datetime) -> dict[str, Any]:
    return {"generated_at_utc": now.isoformat(timespec="seconds"), "schema_version": SCHEMA}


def write_latest(out: Path, *, ledger, panel, latest_date, names, bundle, manifest, now) -> None:
    today = ledger.loc[ledger["date"].eq(latest_date)]
    if today.empty:
        raise RuntimeError(f"No frozen scores for the latest session {latest_date.date()}.")
    features = list(CORE_TECHNICAL_FEATURES)
    cross = panel.loc[panel["date"].eq(latest_date)].set_index("ticker")
    medians = {f: finite(cross[f].median()) for f in features}
    rows = []
    count = int(len(today))
    for item in today.sort_values("rank").itertuples(index=False):
        values = cross.loc[item.ticker] if item.ticker in cross.index else None
        close = finite(values["close"], 4) if values is not None else None
        if close is None or close <= 0:
            raise RuntimeError(f"Missing close for ranked ticker {item.ticker} on {latest_date.date()}")
        rows.append(
            {
                "t": item.ticker,
                "n": names.get(item.ticker, item.ticker),
                "r": int(item.rank),
                "s": finite(item.score, 6),
                "c": close,
                "f": [finite(values[f], 5) for f in features],
            }
        )
    importances = getattr(bundle["model"], "feature_importances_", None)
    payload = {
        **provenance(now),
        "date": latest_date.date().isoformat(),
        "mode": str(today["mode"].iloc[0]),
        "count": count,
        "model": {
            "configuration": manifest.get("model_configuration"),
            "sha256": manifest.get("model_sha256"),
            "training_end": manifest.get("training_end"),
            "horizon_days": HORIZON,
        },
        "features": [
            {
                "key": f,
                "label": FEATURE_LABELS.get(f, f),
                "importance": finite(importances[i], 4) if importances is not None else None,
                "median": medians[f],
            }
            for i, f in enumerate(features)
        ],
        "rows": rows,
    }
    write_json(payload, out / "latest.json")


def write_tickers(out: Path, *, forecasts, fwd20, ledger, names, now) -> None:
    directory = out / "tickers"
    directory.mkdir(parents=True, exist_ok=True)
    realized = fwd20.stack().rename("fwd").reset_index()
    realized.columns = ["date", "ticker", "fwd"]
    medians = fwd20.median(axis=1, skipna=True).rename("median")
    merged = forecasts.merge(realized, on=["date", "ticker"], how="left").merge(
        medians, left_on="date", right_index=True, how="left"
    )
    recent_dates = sorted(ledger["date"].unique())[-60:]
    recent = rank_frame(ledger.loc[ledger["date"].isin(recent_dates), ["date", "ticker", "score"]])
    recent_by = {t: g for t, g in recent.groupby("ticker")}
    index = []
    written = set()
    for ticker, group in merged.groupby("ticker"):
        group = group.sort_values("date")
        history = [
            [
                d.date().isoformat(),
                int(r),
                int(n),
                finite(f, 5),
                finite(m, 5),
                s,
            ]
            for d, r, n, f, m, s in zip(group["date"], group["rank"], group["count"], group["fwd"], group["median"], group["segment"])
        ]
        live = recent_by.get(ticker)
        payload = {
            **provenance(now),
            "ticker": ticker,
            "name": names.get(ticker, ticker),
            "columns": ["date", "rank", "of", "realized_20d", "universe_median_20d", "segment"],
            "history": history,
            "recent": [] if live is None else [[d.date().isoformat(), int(r), int(n)] for d, r, n in zip(live["date"], live["rank"], live["count"])],
        }
        name = ticker_file_name(ticker)
        write_json(payload, directory / name)
        written.add(name)
        index.append([ticker, names.get(ticker, ticker), name])
    for stale in directory.glob("*.json"):
        if stale.name not in written:
            stale.unlink()
    write_json({**provenance(now), "tickers": sorted(index)}, out / "tickers.json")


def write_panel(out: Path, *, forecasts, adj, spy, grid, training_end, now) -> None:
    tickers = sorted(adj.columns)
    position = {t: i for i, t in enumerate(tickers)}
    grid_list = [d for d in grid if d in set(forecasts["date"])]
    by_date = {d: g.sort_values("rank") for d, g in forecasts.groupby("date")}
    dates, tops, returns, bench, segments = [], [], [], [], []
    for current, following in zip(grid_list[:-1], grid_list[1:]):
        block = adj.loc[following] / adj.loc[current] - 1.0
        ranked = by_date[current]
        dates.append(current.date().isoformat())
        tops.append([position[t] for t in ranked["ticker"].head(PANEL_TOP) if t in position])
        returns.append([None if pd.isna(block[t]) else int(round(float(block[t]) * 10000)) for t in tickers])
        bench.append(int(round(float(spy.loc[following] / spy.loc[current] - 1.0) * 10000)))
        segments.append(str(ranked["segment"].iloc[0]))
    payload = {
        **provenance(now),
        "step_sessions": GRID_STEP,
        "units": "basis points over the following block of 5 sessions",
        "frozen_training_end": training_end.date().isoformat(),
        "tickers": tickers,
        "dates": dates,
        "segment": segments,
        "top": tops,
        "returns": returns,
        "spy": bench,
    }
    write_json(payload, out / "panel.json")


def write_challenge(out: Path, *, ledger, history, sessions, names, now) -> None:
    recent = list(sessions[-CHALLENGE_SESSIONS:])
    closes = history.loc[history["date"].isin(recent)].pivot(index="date", columns="ticker", values="close")
    closes = closes.reindex(recent).apply(pd.to_numeric, errors="coerce")
    tickers = sorted(t for t in closes.columns if t != BENCHMARK)
    top10 = {}
    for date, group in ledger.loc[ledger["date"].isin(recent)].groupby("date"):
        top10[date.date().isoformat()] = group.sort_values("rank")["ticker"].head(10).tolist()
    payload = {
        **provenance(now),
        "horizon_sessions": HORIZON,
        "close_time": "16:00 America/New_York",
        "dates": [d.date().isoformat() for d in recent],
        "tickers": tickers,
        "names": [names.get(t, t) for t in tickers],
        "closes": [[finite(closes.at[d, t], 4) for t in tickers] for d in recent],
        "spy": [finite(closes.at[d, BENCHMARK], 4) if BENCHMARK in closes.columns else None for d in recent],
        "model_top10": top10,
    }
    write_json(payload, out / "challenge.json")
    digest = hashlib.sha256((out / "challenge.json").read_bytes()).hexdigest()
    print("Challenge data sha256", digest[:12])


if __name__ == "__main__":
    raise SystemExit(main())
