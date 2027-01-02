"""Measure availability, never calculate labels or admit securities."""
from pathlib import Path
from collections import Counter
import json
import pandas as pd
from lab.discovery.panel import load_inputs, restore_discovery_history, rebalance_dates, members_on


def counts(prices, members):
    if prices.index.max() >= pd.Timestamp("2020-01-01"):
        raise ValueError("Development observations only")
    rows = {}
    for day in rebalance_dates(prices.index, "2012-01-01", "2019-12-31"):
        i = prices.index.get_loc(day)
        dates = prices.index
        available = set(prices.columns[prices.iloc[i].gt(0)])
        enter = set(prices.columns[prices.iloc[i+1].gt(0)]) if i+22 < len(dates) else set()
        exit_quotes = set(prices.columns[prices.iloc[i+22].gt(0)]) if i+22 < len(dates) else set()
        for ticker in members_on(members, day):
            stats = rows.setdefault(ticker, Counter())
            stats["months"] += 1
            stats["priced"] += int(ticker in available)
            if ticker in available and ticker in enter:
                stats["entries"] += 1
                if ticker in exit_quotes:
                    stats["exit_quotes"] += 1
    return rows


def analyze(folder):
    inp = load_inputs(folder, Path("data/phase2/sp500_membership.csv"))
    for key in ("prices", "closes", "volume", "split_after"):
        setattr(inp, key, getattr(inp, key).loc[:"2019-12-31"].copy())
    inp.facts = inp.facts.loc[inp.facts.filed < "2020-01-01"].copy()
    raw = counts(inp.prices, inp.membership)
    restore_discovery_history(inp)
    reviewed = counts(inp.prices, inp.membership)
    for stage in [raw, reviewed]:
        totals = sum(stage.values(), Counter())
        print(len(stage), dict(totals), "never", sum(r["priced"] == 0 for r in stage.values()),
              "partial", sum(0 < r["priced"] < r["months"] for r in stage.values()))
    deferral = {}
    for symbol, stats in sorted(reviewed.items()):
        if stats["priced"] < stats["months"] or stats["exit_quotes"] < stats["entries"]:
            deferral[symbol] = dict(months=stats["months"], priced=stats["priced"],
                                    entries=stats["entries"], exit_quotes=stats["exit_quotes"])
    return deferral


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    results = analyze(Path("data/phase2/inputs"))
    with args.out.open("x") as file:
        json.dump(results, file, indent=2)
