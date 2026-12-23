from unittest.mock import Mock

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
    provider.fetch.side_effect = [FIRST, retry]
    out = fetch_close(provider, REQ, DAY)
    assert provider.fetch.call_args.args[0].tickers == ("B",)
    assert out.adj_close.tolist() == [10, 10, 11]
    assert out.date.max() == pd.Timestamp(DAY)


@pytest.mark.parametrize("second", [FIRST, RuntimeError("offline"), bars([("B", DAY, 11)])])
def test_stale_or_truncated_retry_never_creates_a_mark(second):
    provider = Mock()
    provider.fetch.side_effect = [FIRST, second]
    pd.testing.assert_frame_equal(fetch_close(provider, REQ, DAY), FIRST)


def test_no_duplicate_requests_for_complete_series():
    provider = Mock()
    provider.fetch.return_value = bars([("A", DAY, 10), ("B", DAY, 20)])
    fetch_close(provider, REQ, DAY)
    provider.fetch.assert_called_once_with(REQ)
    with pytest.raises(ValueError):
        fetch_close(provider, REQ, PREV)
