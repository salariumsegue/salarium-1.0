"""One bounded refetch for delayed Yahoo daily bars on governed runs."""
from datetime import date, timedelta
from tempfile import TemporaryDirectory

import pandas as pd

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
        return raw

    with TemporaryDirectory() as scratch:
        recent = YahooMarketDataProvider(
            scratch, downloader=rolling, optional_symbols=provider.optional_symbols,
            batch_size=provider.batch_size, retries=provider.retries,
            retry_delay_seconds=provider.retry_delay_seconds,
        )
        return recent.fetch(request)


def fetch_close(provider, request, target):
    day = date.fromisoformat(target)
    if request.end_date != (day + timedelta(days=1)).isoformat():
        raise ValueError("Paper request end must immediately follow EXPECTED_CLOSE")
    close = pd.Timestamp(day)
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
