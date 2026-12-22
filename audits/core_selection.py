"""Compare Core and momentum ranks on an identical dated universe.

Input: one row per (signal_date, ticker) with entry_date, exit_date, sector,
core_score, momentum (12-1, known at signal close), total_return, cash_return.
Prices and returns are explicit inputs, never invented. This is a ranking-only
comparison at equal stock weighting, not an actual-account P&L attribution.
"""
from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd

from src.multi_portfolio import transact


def compare(panel, n=10):
    panel = panel.copy()
    for key in ("signal_date", "entry_date", "exit_date"):
        panel[key] = pd.to_datetime(panel[key], errors="raise")
    for key in ("core_score", "momentum", "total_return", "cash_return"):
        panel[key] = pd.to_numeric(panel[key], errors="raise")
    if (panel.empty or panel.duplicated(["signal_date", "ticker"]).any()
            or panel["ticker"].isna().any() or panel["sector"].isna().any()
            or not np.isfinite(panel[["core_score", "momentum", "total_return", "cash_return"]]).all().all()
            or (panel[["total_return", "cash_return"]] <= -1).any().any()
            or not ((panel.signal_date < panel.entry_date) & (panel.entry_date < panel.exit_date)).all()):
        raise ValueError("Require complete dated signals and next-entry marked returns")
    books = {key: {} for key in ("core", "momentum", "sector_matched_momentum")}
    records, prior_exit = [], None
    for signal_date, group in panel.groupby("signal_date", sort=True):
        if len(group) < n or any(group[k].nunique() != 1 for k in ("entry_date", "exit_date", "cash_return")):
            raise ValueError("Mismatched selection universe or holding intervals")
        entry, end = group.entry_date.iloc[0], group.exit_date.iloc[0]
        if prior_exit is not None and entry != prior_exit:
            raise ValueError("Require contiguous, nonoverlapping intervals")
        prior_exit = end
        core = group.sort_values(["core_score", "ticker"], ascending=[False, True]).head(n)
        mom = group.sort_values(["momentum", "ticker"], ascending=[False, True])
        matched = pd.concat([mom[mom.sector.eq(sector)].head(count)
                             for sector, count in core.sector.value_counts().items()])
        returns = group.set_index("ticker").total_return.to_dict()
        returns["BIL"] = group.cash_return.iloc[0]
        row = {"signal_date": signal_date.date().isoformat(), "eligible": len(group)}
        for key, picks in zip(books, (core, mom.head(n), matched)):
            weights = {name: .75/n for name in picks.ticker}
            weights["BIL"] = .25
            book = books[key]
            start = sum(book.values()) if book else 1.
            trade_prices = dict.fromkeys(set(book) | set(weights), 1.)
            positions, cost, _ = transact(start, book, weights, trade_prices, 10.)
            books[key] = {t: value * (1 + returns[t]) for t, value in positions.items()}
            row[key] = {"return": sum(books[key].values())/start-1, "cost": cost/start}
        records.append(row)
    return {"scope": "equal-weight rank diagnostic; 75% equity; 10 bps turnover",
            "intervals": records, "ending_nav": {k: sum(v.values()) for k, v in books.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("signal_panel", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(pd.read_csv(args.signal_panel)), indent=2))
