"""One bounded refetch for delayed Yahoo daily bars on governed runs."""
from datetime import date, timedelta
import pandas as pd

from src.data_sources.market_data import MarketDataRequest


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

    # Vary both boundaries to avoid replaying an incomplete cached response.
    # Keep a whole adjusted series per name, never splice single adjusted bars.
    retry = MarketDataRequest.create(
        delayed, pd.Timestamp(request.start_date) - pd.Timedelta(days=7),
        day + timedelta(days=2),
    )
    try:
        fresh = provider.fetch(retry)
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
