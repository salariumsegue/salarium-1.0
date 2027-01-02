import json
import pandas as pd
import pytest

from audits.core_panel import export, roster
from audits.core_selection import compare
from audits.event_support import assess
from audits.historical_support import counts
from scripts.reconcile_discovery import review


def test_industry_is_strictly_prior():
    signal = dict(as_of="2026-12-11", frozen={"A": 1, "B": 2, "C": 3},
                  scores={"A": dict(core=1, momentum=2), "B": dict(core=2, momentum=3)})
    labels = [dict(cik=1, adsh="past", filed="2026-09-15", sic=3700),
              dict(cik=1, adsh="future", filed="2026-12-11", sic=6100)]
    result = roster(signal, {"A": 1}, labels)
    assert result["rows"][0]["accession"] == "past"
    assert result["excluded"] == {"B": "unmapped", "C": "missing_momentum"}


def test_panel_identical_budget_and_exits():
    d = "2026-12-11"
    dates = dict(entry_date="2026-12-14", exit_date="2026-12-29")
    rows = [dict(signal_date=d, ticker=str(i), sector="one", core_score=i, momentum=-i)
            for i in range(12)]
    fixed = dict(periods=[dict(signal_date=d, **dates)], days={d: dict(rows=rows)})
    data = pd.DataFrame([dict(**dates, ticker=t, total_return=i / 1000, verified=True,
                              source="fixture", vintage="A")
                         for i, t in enumerate([str(j) for j in range(12)] + ["BIL"])])
    result = compare(export(fixed, data, "2026-12-29"))["ending_nav"]
    assert result["core"] > result["momentum"] == result["sector_matched_momentum"]
    with pytest.raises(ValueError, match="No mature"):
        export(fixed, data, "2026-12-28")
    for invalid in [data.iloc[1:], data.iloc[:-1], data.assign(verified=False),
                    pd.concat([data, data.iloc[:1]]), data.assign(vintage=data.index)]:
        with pytest.raises(ValueError):
            export(fixed, invalid, "2026-12-29")
    fixed["periods"][0]["exit_date"] = "2026-12-30"
    with pytest.raises(ValueError, match="calendar"):
        export(fixed, data, "2026-12-31")


def test_quote_availability_never_fills_exits():
    dates = pd.bdate_range("2019-09-01", periods=55)
    prices = pd.DataFrame(dict(A=1., B=2.), index=dates)
    members = pd.DataFrame(dict(ticker=["A","B","C"], start=["2010-01-01"] * 3, end=[""] * 3))
    prices.loc[dates[dates.get_loc("2019-09-30") + 22], "A"] = float("nan")
    outcome = counts(prices, members)
    assert outcome["B"]["exit_quotes"] == outcome["A"]["exit_quotes"] + 1
    assert outcome["C"]["months"] > 0 and not outcome["C"]["entries"]


def test_metadata_screen_keeps_missing_peers_unknown():
    sample = dict(inspected={"1": 1}, deferred={"4": "absent"},
                  events=[dict(filed="2015-03-02", mechanism="mixed", cik=1)])
    data = pd.DataFrame(dict(cik=[1, 2], market_cap=[10, 11], sector=["a", "a"],
                         date=pd.to_datetime(["2015-02-27", "2015-02-27"])))
    assert assess(sample, data)["events"][0]["possible_peers"] == 1
    assert assess(sample, data.iloc[:0])["events"][0]["possible_peers"] is None


def test_discovery_evidence_is_consistent():
    result = review()
    assert result["trials"] >= 62
    json.dumps(result, allow_nan=False)


def test_total_return_requires_dates_marks_and_dividend_basis():
    from audits.verify_panel import validate
    dates = ["2026-12-14", "2026-12-15"]
    stamps = [int(pd.Timestamp(d, tz="UTC").timestamp()) for d in dates]
    info = dict(meta=dict(symbol="X"), timestamp=stamps,
                indicators=dict(quote=[dict(close=[100, 99])], adjclose=[dict(adjclose=[99, 99])]),
                events={"dividends": {"paid": dict(date=stamps[1], amount=1)}})
    assert validate(info, "X", dates, [100, 99]) == 0
    with pytest.raises(ValueError, match="Endpoint"):
        validate(info, "X", dates, [100, 101])
    with pytest.raises(ValueError, match="Session"):
        validate(info, "X", dates[::-1], [100, 99])
    with pytest.raises(ValueError, match="adjustment"):
        validate(dict(info, events={}), "X", dates, [100, 99])
