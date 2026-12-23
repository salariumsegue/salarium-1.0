import json

import pytest

from audits.core_gap import PUBLIC, attribute


def book():
    def row(day, symbol, nav, trades, fee=0):
        return dict(date=day, nav=nav, cost=fee, holdings=[
            dict(ticker=symbol, value=nav, price=nav, shares=1)
        ], trades=trades)

    rows = [row("2026-10-06", "A", 100, []),
            row("2026-12-11", "B", 79, [dict(ticker="A", dollars=-80),
                                       dict(ticker="B", dollars=79)], 1),
            row("2026-12-14", "B", 94, [])]
    return dict(portfolios=[dict(key="core", observations=rows)], starting_capital=100,
                launch_date=rows[0]["date"], signal_date=rows[-1]["date"],
                benchmark=[dict(date=r["date"], nav=n) for r, n in zip(rows, [100, 90, 99])])


def test_rebalance_and_unequal_nav_bridge():
    result = attribute(book())
    assert len(result["intervals"]) == 2
    assert result["pnl_by_ticker"] == {"A": -20, "B": 15}
    assert result["excess_by_ticker"] == pytest.approx({"A": -10, "B": 7.1})
    assert result["components"]["prior_gap_growth"] == pytest.approx(-1.1)
    assert result["gap"] == -5
    assert attribute(book(), "2026-12-11")["gap"] == -11


def test_missing_trade_and_wrong_calendar_fail_closed():
    bad = book()
    bad["portfolios"][0]["observations"][1]["trades"].pop(0)
    with pytest.raises(ValueError):
        attribute(bad)
    bad = book()
    bad["benchmark"][1]["date"] = "2026-12-10"
    with pytest.raises(ValueError):
        attribute(bad)


def test_published_december_gap():
    result = attribute(json.loads(PUBLIC.read_text()), "2026-12-22")
    assert len(result["intervals"]) == 8
    assert result["gap"] == pytest.approx(-11038.69, abs=.01)
    assert result["intervals"][0]["gap_change"] == pytest.approx(-10017.81, abs=.01)
    assert result["intervals"][-1]["gap_change"] == pytest.approx(-2428.59, abs=.01)
    assert result["excess_by_ticker"]["CTVA"] == pytest.approx(-3476.81, abs=.01)
    assert result["components"]["bil_vs_spy"] == pytest.approx(1594.03, abs=.01)
