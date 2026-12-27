import pandas as pd
import pytest
from phase3.legacy_prices import isolate, review


def test_recycled_ticker_and_non_membership_excluded():
    members = pd.DataFrame([dict(ticker="LB", start="2018-01-01", end="2021-08-03")])
    data = pd.DataFrame(dict(date=["2019-01-02","2019-01-02","2017-12-31","2020-01-02"],
                             ticker=["LB","BBWI","BBWI","BBWI"], volume=10, close=2, adj_close=2))
    assert isolate(data, members, "LB").source_symbol.tolist() == ["BBWI"]
    with pytest.raises(ValueError, match="Ambiguous"):
        isolate(pd.concat([data,data], ignore_index=True), members, "LB")


def test_peer_review_requires_one_hundred_changes():
    rows = pd.DataFrame(dict(date=pd.date_range("2018-01-01", periods=101), ticker="GPS", close=range(1,102)))
    assert review(rows, rows)["matched"]
    assert not review(rows, rows.iloc[1:])["matched"]
