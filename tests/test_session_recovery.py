import json
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from scripts.archive_closes import archive
from src.data_sources.market_data import MarketDataRequest
from src.data_sources.paper_close import fetch_close, require_session
from src.data_sources.yahoo_market_data import YahooMarketDataProvider


def test_current_benchmark_and_cash_required():
    day = pd.Timestamp("2026-12-23")
    rows = pd.DataFrame(dict(date=[day, day], ticker=["SPY", "BIL"],
                             close=[101., 102.], adj_close=[101., 102.]))
    require_session(rows, [day], day, {"SPY", "BIL"})
    with pytest.raises(ValueError, match="Stale"):
        require_session(rows, [day], "2026-12-24", {"SPY"})
    rows.loc[1, "adj_close"] = float("nan")
    with pytest.raises(ValueError, match="BIL"):
        require_session(rows, [day], day, {"SPY", "BIL"})


def test_long_fetch_preserves_window_and_journals_target(tmp_path, monkeypatch):
    target = "2026-12-22"
    journal = tmp_path / "recovery"
    monkeypatch.setenv("CLOSE_JOURNAL", str(journal))
    cols = pd.MultiIndex.from_product([["Open","High","Low","Volume","Close","Adj Close"],["SPY"]])
    raw = pd.DataFrame([[121.,125.,120.,1000.,123.,123.],[121.,125.,120.,1000.,None,None]],
                       index=pd.to_datetime(["2018-01-02",target]),columns=cols)
    request = MarketDataRequest.create(["SPY"], "2017-06-01", "2026-12-23")
    provider = YahooMarketDataProvider(tmp_path, downloader=Mock(return_value=raw), retries=1)
    with patch("src.data_sources.paper_close.yf.Ticker"), patch(
        "src.data_sources.paper_close.verified_pair", return_value=(123.,123.)
    ):
        result = fetch_close(provider, request, target)
    assert len(result) == 2 and result.date.min() == pd.Timestamp("2018-01-02")
    assert provider.downloader.call_count == 1 and not provider.cache_path(request).exists()
    records = tmp_path / "observations"
    archive(journal, records, target)
    assert json.loads((records / (target+".json")).read_text())["closes"] == {"SPY":123.}
    with pytest.raises(FileExistsError):
        archive(journal, records, target)
    with pytest.raises(ValueError, match="date"):
        archive(journal, records, "2026-12-23")
    journal.write_text(journal.read_text() + journal.read_text().replace("123.0","121.0"))
    with pytest.raises(ValueError, match="Inconsistent"):
        archive(journal, records, target)
