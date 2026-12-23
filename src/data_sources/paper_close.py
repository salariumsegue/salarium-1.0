"""One bounded refetch for delayed Yahoo daily bars on governed runs."""
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
import os
import json
from math import isfinite
from tempfile import TemporaryDirectory

import pandas as pd
import yfinance as yf

from src.data_sources.yahoo_market_data import YahooMarketDataProvider

from src.data_sources.market_data import MarketDataRequest


def _recent_bars(provider, request):
    # Yahoo's rolling range query is served separately from start/end requests.
    # Never write its results into the date-keyed cache.
    def rolling(**kwargs):
        kwargs.pop("start")
        kwargs.pop("end")
        raw = provider.downloader(period="1y", **kwargs)
        if "AAPL" in kwargs["tickers"]:
            target = pd.Timestamp(request.end_date) - pd.Timedelta(days=1)
            print("Yahoo rolling daily response through", raw.index.max())
            if isinstance(raw.columns, pd.MultiIndex):
                row = raw.loc[raw.index == target]
                counts = row.notna().sum().groupby(level=0).sum().to_dict()
                print("Target daily field counts in first delayed batch", counts)
        return confirm_closes(raw, pd.Timestamp(request.end_date) - pd.Timedelta(days=1))

    with TemporaryDirectory() as scratch:
        recent = YahooMarketDataProvider(
            scratch, downloader=rolling, optional_symbols=provider.optional_symbols,
            batch_size=provider.batch_size, retries=provider.retries,
            retry_delay_seconds=provider.retry_delay_seconds,
        )
        return recent.fetch(request)


def fetch_close(provider, request, target):
    from src.data_sources.restore_session import restore_session
    return restore_session(_fetch_close(provider, request, target))


def _fetch_close(provider, request, target):
    day = date.fromisoformat(target)
    if request.end_date != (day + timedelta(days=1)).isoformat():
        raise ValueError("Paper request end must immediately follow EXPECTED_CLOSE")
    close = pd.Timestamp(day)
    if (day - date.fromisoformat(request.start_date)).days > 365:
        # A one-year retry cannot replace the long research / visitor series.
        # Check the original daily responses in memory, without a second download
        # or writing recovered values to the shared raw cache.
        def checked(**kwargs):
            return confirm_closes(provider.downloader(**kwargs), close)
        with TemporaryDirectory() as scratch:
            verified = YahooMarketDataProvider(
                scratch, downloader=checked, optional_symbols=provider.optional_symbols,
                batch_size=provider.batch_size, retries=provider.retries,
                retry_delay_seconds=provider.retry_delay_seconds,
            )
            frame = verified.fetch(request)
            return frame[frame.date.between(pd.Timestamp(request.start_date), close)]
    frame = provider.fetch(request)
    frame = frame[frame.date.between(pd.Timestamp(request.start_date), close)]
    current = set(frame.loc[frame.date == close, "ticker"])
    # No history at all (e.g. WBD) is already handled by provider policy.
    delayed = sorted(set(frame.ticker) - current)
    print(f"Yahoo {target}: {len(current)}/{len(request.tickers)} current, "
          f"{len(delayed)} delayed, latest bar {frame.date.max()}")
    if not delayed:
        return frame

    # Both governed requests have 180-day lookbacks.
    # Keep a whole adjusted series per name, never splice single adjusted bars.
    retry = MarketDataRequest.create(
        delayed, request.start_date, request.end_date,
    )
    try:
        fresh = _recent_bars(provider, retry)
    except RuntimeError as exc:
        print(f"Yahoo retry unavailable: {exc}")
        return frame  # Caller still requires exact date, coverage and held prices.
    fresh = fresh[fresh.date.between(pd.Timestamp(request.start_date), close)]
    repaired = set(fresh.loc[fresh.date == close, "ticker"]) & set(delayed)
    # A truncated replacement must not silently discard any known observations.
    old_keys = pd.MultiIndex.from_frame(frame.loc[frame.ticker.isin(repaired), ["ticker", "date"]])
    new_keys = pd.MultiIndex.from_frame(fresh[["ticker", "date"]])
    repaired.difference_update(old_keys.difference(new_keys).get_level_values("ticker"))
    print(f"Yahoo {target}: recovered {len(repaired)}/{len(delayed)} delayed series")
    return pd.concat([frame[~frame.ticker.isin(repaired)], fresh[fresh.ticker.isin(repaired)]],
                     ignore_index=True).sort_values(["ticker", "date"]).reset_index(drop=True)


def verified_pair(day, meta, weekly, low, high):
    """Latest US regular close only. Never substitute a prior or intraday trade."""
    stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="America/New_York")
    if stamp.date() != day.date() or stamp.hour != 16 or stamp.minute >= 5:
        return None
    if meta.get("currency") != "USD" or meta.get("exchangeTimezoneName") != "America/New_York":
        return None
    if weekly.empty or weekly.index[-1].date() != day.date() - timedelta(days=day.weekday()):
        return None
    close = float(weekly.Close.iloc[-1])
    adj = float(weekly["Adj Close"].iloc[-1])
    quote = float(meta["regularMarketPrice"])
    if not all(isfinite(v) and v > 0 for v in (low, high, quote, close, adj)):
        return None
    # Same-provider cross-check. Reject any unexplained adjustment or disagreement.
    if adj != close or abs(quote - close) > 0.0001 + 1e-7 * close or not low <= close <= high:
        return None
    return close, adj


def confirm_closes(raw, day):
    """Only fill a missing pair on an existing daily bar. No new rows or volume."""
    if not isinstance(raw.columns, pd.MultiIndex) or raw.empty or raw.index.max() != day:
        return raw
    fields = ("Open", "High", "Low", "Volume", "Close", "Adj Close")
    def lookup(symbol):
        try:
            if not all((k, symbol) in raw.columns for k in fields):
                return None
            op, hi, lo, vol, close, adj = [raw.at[day, (k, symbol)] for k in fields]
            if not (pd.isna(close) and pd.isna(adj) and vol > 0 and 0 < lo <= op <= hi):
                return None
            ticker = yf.Ticker(symbol)
            weekly = ticker.history(period="3mo", interval="1wk", auto_adjust=False,
                                    actions=False, timeout=8)
            return verified_pair(day, ticker.history_metadata, weekly, lo, hi)
        except Exception as exc:
            print(f"Close unavailable for {symbol}: {type(exc).__name__}")
            return None

    names = list(raw.columns.get_level_values(1).unique())
    with ThreadPoolExecutor(max_workers=6) as pool:
        pairs = list(pool.map(lookup, names))
    matched = []
    for symbol, pair in zip(names, pairs):
        if pair:
            raw.at[day, ("Close", symbol)], raw.at[day, ("Adj Close", symbol)] = pair
            matched.append(symbol)
    if matched:
        journal = os.environ.get("CLOSE_JOURNAL")
        if journal:
            with open(journal, "a", encoding="utf-8") as out:
                print(json.dumps({"date": str(day.date()), "closes": {
                    t: float(raw.at[day, ("Close", t)]) for t in matched
                }}, allow_nan=False), file=out)
        print(f"Yahoo regular-session and weekly fields agreed for {day.date()}:", ",".join(matched))
    return raw


def require_session(history, sessions, target, required):
    """Require the exact exchange close and complete benchmark/cash quotes."""
    day = pd.Timestamp(target)
    if not len(sessions) or sessions[-1] != day:
        latest = sessions[-1] if len(sessions) else "none"
        raise ValueError(f"Stale feed. Expected {day.date()}, latest eligible session {latest}")
    marks = history.loc[history.date == day].set_index("ticker")
    for symbol in sorted(required):
        if symbol not in marks.index or not all(
            isfinite(marks.at[symbol, col]) and marks.at[symbol, col] > 0
            for col in ("close", "adj_close")
        ):
            raise ValueError(f"Missing {symbol} close on {day.date()}")
