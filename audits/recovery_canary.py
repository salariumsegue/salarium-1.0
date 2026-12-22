"""RECOVERY-CANARY-01, preregistered development-only SPY/BIL proxy comparison."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.multi_portfolio import target_weights, transact


def load_prices(path):
    rows = pd.read_csv(path, parse_dates=["date"])
    rows = rows[(rows.date >= "2008-01-01") & (rows.date < "2020-01-01")]
    prices = rows[rows.ticker.isin(["SPY", "BIL"])].pivot(
        index="date", columns="ticker", values="adj_close"
    ).sort_index()
    if len(prices) < 2900 or prices.isna().any().any() or not np.isfinite(prices.to_numpy()).all() or (prices <= 0).any().any():
        raise ValueError("Incomplete proxy data")
    return prices


def simulate(prices, recovery):
    if prices.index.max() >= pd.Timestamp("2020-01-01"):
        raise ValueError("Holdout data are not permitted")
    peak, prior_nav, changed = 1., 1., 0
    navs, shares, prev_month = [], {}, None
    sma = prices.SPY.rolling(200).mean().shift(1)
    prev_spy = prices.SPY.shift(1)
    policy = {"controller": True, "oil_budget": 0}
    for date, values in prices.iterrows():
        px = values.to_dict()
        marked = {k: shares[k] * px[k] for k in shares}
        nav = sum(marked.values()) if shares else 1.
        month = (date.year, date.month)
        if month != prev_month:
            target = target_weights({"SPY": 1.}, policy, prior_nav, peak)
            if recovery and prev_spy[date] > sma[date] and target["SPY"] < .10:
                target = {"SPY": .10, "BIL": .90}
                changed += 1
            shares, cost, _ = transact(nav, marked, target, px, 10.)
            nav -= cost
        navs.append(nav)
        peak, prior_nav, prev_month = max(peak, nav), nav, month
    arr = np.array([1., *navs])
    return {"terminal_nav": float(arr[-1]),
            "max_drawdown": float((arr / np.maximum.accumulate(arr) - 1).min()),
            "sessions_below_initial": int((arr[1:] < 1).sum()), "altered_targets": changed}


def main():
    prices = load_prices(Path("reports/experiments/crisis_diversifier_proxy_prices.csv"))
    baseline, canary = (simulate(prices, b) for b in (False, True))
    verdict = "inconclusive" if not canary["altered_targets"] else (
        "development criteria met" if canary["terminal_nav"] > baseline["terminal_nav"]
        and canary["max_drawdown"] >= baseline["max_drawdown"] - .01 else "rejected"
    )
    print(json.dumps({"baseline": baseline, "canary": canary, "verdict": verdict}, indent=2))


if __name__ == "__main__":
    main()
