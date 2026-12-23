from unittest.mock import Mock, patch

import pandas as pd
import pytest

from src.data_sources.market_data import MarketDataRequest
from src.data_sources.paper_close import fetch_close


def bars(rows):
    frame = pd.DataFrame(rows, columns=["ticker", "date", "adj_close"])
    frame["date"] = pd.to_datetime(frame.date)
    return frame


DAY = "2026-12-22"
PREV = "2026-12-21"
REQ = MarketDataRequest.create(["A", "B", "WBD"], PREV, "2026-12-23")
FIRST = bars([("A", DAY, 10), ("B", PREV, 20)])


def test_repair_whole_series_and_clip():
    provider = Mock()
    retry = bars([("B", PREV, 10), ("B", DAY, 11), ("B", "2026-12-23", 100)])
    provider.fetch.return_value = FIRST
    with patch("src.data_sources.paper_close._recent_bars", return_value=retry) as recent:
        out = fetch_close(provider, REQ, DAY)
    assert recent.call_args.args[1].tickers == ("B",)
    assert out.adj_close.tolist() == [10, 10, 11]
    assert out.date.max() == pd.Timestamp(DAY)


@pytest.mark.parametrize("second", [FIRST, RuntimeError("offline"), bars([("B", DAY, 11)])])
def test_stale_or_truncated_retry_never_creates_a_mark(second):
    provider = Mock()
    provider.fetch.return_value = FIRST
    with patch("src.data_sources.paper_close._recent_bars", side_effect=[second]):
        pd.testing.assert_frame_equal(fetch_close(provider, REQ, DAY), FIRST)


def test_no_duplicate_requests_for_complete_series():
    provider = Mock()
    provider.fetch.return_value = bars([("A", DAY, 10), ("B", DAY, 20)])
    fetch_close(provider, REQ, DAY)
    provider.fetch.assert_called_once_with(REQ)
    with pytest.raises(ValueError):
        fetch_close(provider, REQ, PREV)


def test_rolling_query_uses_independent_cache_and_excludes_next_session(tmp_path):
    from src.data_sources.yahoo_market_data import YahooMarketDataProvider

    def download(**kwargs):
        dates = [PREV]
        if "period" in kwargs:
            assert kwargs["period"] == "1y" and "start" not in kwargs and "end" not in kwargs
            dates += [DAY, "2026-12-23"]
        return pd.DataFrame(dict(Open=10., High=11., Low=9., Close=10., Volume=100.),
                            index=pd.to_datetime(dates))

    provider = YahooMarketDataProvider(tmp_path, downloader=download, retries=1)
    request = MarketDataRequest.create(["AAPL"], PREV, "2026-12-23")
    result = fetch_close(provider, request, DAY)
    assert result.date.tolist() == list(pd.to_datetime([PREV, DAY]))
    assert provider.fetch(request).date.max() == pd.Timestamp(PREV)
