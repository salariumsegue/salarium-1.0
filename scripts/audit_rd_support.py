"""RDY-02. No forward labels, strategy selection or ledger writes."""
from pathlib import Path
import json
import pandas as pd
from lab.discovery import disclosures
from lab.discovery.panel import (load_inputs, restore_discovery_history, build_panel,
                                 _asof, MAX_AGE_DAYS, members_on, rebalance_dates)
from lab.discovery.signals import score

START, END = "2012-01-01", "2019-12-31"


def aligned(table):
    """Require an exact three-way fiscal match and wait for the final filing."""
    keys = ["ticker", "start", "end"]
    left = table.loc[table.field.eq("rnd")]
    right = table.loc[table.field.eq("payout")]
    hits = left.merge(right, on=keys, suffixes=("", "_cash"), validate="one_to_one")
    hits["filed"] = hits[["filed", "filed_cash"]].max(axis=1)
    hits = hits.sort_values("filed").drop_duplicates(["ticker", "end"])
    return pd.concat([hits.assign(field="rnd"), hits.assign(field="cash", val=hits.val_cash)])[
        disclosures.COLUMNS]


def summarize(p, signal):
    n = signal.notna().groupby(p.date).sum()
    counts = p.member_count.groupby(p.date).first()
    out = dict(stock_months=int(n.sum()), coverage=round(float((n / counts).mean()), 5),
               months_50=int((n >= 50).sum()), months=len(counts))
    ranks = p.assign(value=signal).pivot(index="date", columns="ticker", values="value")
    ranks.index = ranks.index.to_period("M")
    for lag in (1, 12):
        rho = []
        for date, x in ranks.iterrows():
            if date-lag not in ranks.index:
                continue
            pair = pd.concat([x, ranks.loc[date-lag]], axis=1).dropna()
            if len(pair) >= 50 and pair.nunique().min() > 1:
                rho.append(pair.iloc[:, 0].rank().corr(pair.iloc[:, 1].rank()))
        out[f"rho_{lag}m"] = round(float(pd.Series(rho).median()), 4) if rho else None
        out[f"pairs_{lag}m"] = len(rho)
    return out


def price_support(inp):
    months = rebalance_dates(inp.prices.index, START, END)
    present, missing = set(), set()
    counts = []
    for day in months:
        universe = members_on(inp.membership, day)
        marks = inp.prices.loc[day].reindex(sorted(universe))
        priced = set(marks.index[marks.gt(0)])
        present.update(priced)
        missing.update(universe - priced)
        counts.append(len(priced))
    return dict(priced_stock_months=sum(counts), any_priced=len(present),
                never_priced=len(missing - present), partial=len(missing & present))


def main():
    inp = load_inputs(Path("data/phase2/inputs"), Path("data/phase2/sp500_membership.csv"))
    for attr in ("prices", "closes", "volume", "split_after"):
        setattr(inp, attr, getattr(inp, attr).loc[:END].copy())
    inp.facts = inp.facts.loc[inp.facts.filed <= END].copy()
    before = price_support(inp)
    restore_discovery_history(inp)
    print("PRICE_MONTHS", json.dumps(dict(raw=before, reviewed=price_support(inp))))
    disclosures.augment(inp)
    table = aligned(inp.disclosures)
    results = {}
    for lag in (0, 90):
        p = build_panel(inp, START, END, lag_days=lag, labels=False)
        if p.fwd.notna().any():
            raise ValueError("Unexpected labels")
        p = p.loc[p.exit_date.notna()].drop(columns="fwd").reset_index(drop=True)
        if lag == 0:
            legacy = score(p, dict(kind="composite", parts=[["rnd_intensity", 1], ["shareholder_yield", 1]]))
            results["legacy"] = summarize(p, legacy)
            results["missing_payout_leg"] = int((legacy.notna() & (p.buybacks.isna() | p.dividends.isna())).sum())
        amounts = _asof(table, p[["ticker", "date"]], lag, MAX_AGE_DAYS, "").reindex(columns=["rnd", "cash"])
        rd = amounts.rnd / p.assets.where(p.assets > 0)
        cash = amounts.cash / p.market_cap.where(p.market_cap > 0)
        valid = rd.notna() & cash.notna()
        signal = (rd.where(valid).groupby(p.date).rank() + cash.where(valid).groupby(p.date).rank()) / 2
        results[f"strict_{lag}"] = summarize(p, signal)
    primary = results["strict_0"]
    results["stop"] = primary["coverage"] < .5 or primary["months_50"] < 24
    print("RDY02", json.dumps(results, allow_nan=False))


if __name__ == "__main__":
    main()
