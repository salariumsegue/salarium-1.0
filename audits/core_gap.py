"""Reconcile Core against the published SPY ledger, using observed intervals only.

Run python -m audits.core_gap [--through YYYY-MM-DD]. Dollar amounts are
unrounded. Holding excess is actual P&L less the change on the same starting
dollars in SPY. BIL represents the defensive sleeve. "prior_gap_growth" is
the previous dollar gap times SPY's interval return. Adding this separately
makes the dollar bridge exact even when the two accounts have different NAVs.
This measures relative performance, not factor-neutral or causal alpha.
"""
from collections import defaultdict
import argparse
from datetime import date
import json
from math import isfinite
from pathlib import Path

PUBLIC = Path(__file__).resolve().parents[1] / "web/public/data/paper_portfolios.json"


def reconcile(actual, expected, label):
    if not isfinite(actual - expected) or abs(actual - expected) > 0.01:
        raise ValueError(f"Unreconciled {label}: {actual} vs {expected}")


def holdings(row):
    values = {}
    for item in row["holdings"]:
        key, amount = item["ticker"], item["value"]
        if key in values or amount <= 0:
            raise ValueError("Duplicate or nonpositive Core holding")
        reconcile(item["price"] * item["shares"], amount, key)
        values[key] = amount
    reconcile(sum(values.values()), row["nav"], "holdings")
    return values


def attribute(book, through=None):
    (core,) = [p for p in book["portfolios"] if p["key"] == "core"]
    rows, spy = core["observations"], book["benchmark"]
    dates = [r["date"] for r in rows]
    if (not dates or dates != sorted(set(dates)) or dates != [b["date"] for b in spy]
            or dates[0] != book["launch_date"] or dates[-1] != book["signal_date"]):
        raise ValueError("Unsynchronized or unordered ledger")
    if through is not None:
        end = dates.index(through) + 1
        rows, spy = rows[:end], spy[:end]
    if len(rows) < 2 or any(not isfinite(b["nav"]) or b["nav"] <= 0 for b in spy):
        raise ValueError("Need two or more positive benchmark marks")
    start = book["starting_capital"]
    reconcile(rows[0]["nav"] + rows[0]["cost"], start, "initial capital")
    opening = rows[0]["nav"] - spy[0]["nav"]
    initial = holdings(rows[0])
    effects, profits = defaultdict(float), defaultdict(float)
    periods = []
    for i, close in enumerate(rows[1:], start=1):
        prev = rows[i-1]
        market = spy[i]["nav"] / spy[i-1]["nav"] - 1
        carry = (prev["nav"] - spy[i-1]["nav"]) * market
        closing = holdings(close)
        # Reverse signed trades to recover the marks *before* rebalancing.
        marks = closing.copy()
        for trade in close["trades"]:
            key = trade["ticker"]
            marks[key] = marks.get(key, 0) - trade["dollars"]
        for key in set(marks) - set(initial):
            reconcile(marks[key], 0, f"new holding {key}")
        if not initial.keys() <= marks.keys() or close["cost"] < 0:
            raise ValueError("Missing exit or negative cost")
        pnl = {k: marks[k] - v for k, v in initial.items()}
        excess = {k: pnl[k] - v * market for k, v in initial.items()}
        for k in initial:
            profits[k] += pnl[k]
            effects[k] += excess[k]
        change = close["nav"] - prev["nav"] - (spy[i]["nav"] - spy[i-1]["nav"])
        reconcile(sum(pnl.values()) - close["cost"], close["nav"] - prev["nav"], "Core P&L")
        reconcile(sum(excess.values()) + carry - close["cost"], change, "gap change")
        periods.append(dict(start=prev["date"], end=close["date"],
                            calendar_days=(date.fromisoformat(close["date"]) -
                                           date.fromisoformat(prev["date"])).days,
                            pnl=pnl, excess=excess, spy_return=market,
                            prior_gap_growth=carry, execution=-close["cost"], gap_change=change))
        initial = closing
    components = dict(opening_gap=opening, stocks_vs_spy=sum(v for k, v in effects.items() if k != "BIL"),
                      bil_vs_spy=effects.get("BIL", 0),
                      prior_gap_growth=sum(p["prior_gap_growth"] for p in periods),
                      execution=sum(p["execution"] for p in periods))
    gap = rows[-1]["nav"] - spy[-1]["nav"]
    reconcile(sum(components.values()), gap, "lifetime gap")
    return dict(launch=dates[0], through=rows[-1]["date"], core_nav=rows[-1]["nav"],
                spy_nav=spy[-1]["nav"], gap=gap, gap_percentage_points=100 * gap / start,
                components=components, pnl_by_ticker=dict(profits),
                excess_by_ticker=dict(sorted(effects.items(), key=lambda pair: pair[1])),
                intervals=periods)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", help="An observed close date, inclusive")
    args = parser.parse_args()
    print(json.dumps(attribute(json.loads(PUBLIC.read_text()), args.through), indent=2, allow_nan=False))
