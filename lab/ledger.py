"""Immutable prediction cohorts, delayed labels and next-close paper comparison."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.agents import review, search, candidate
from lab.learning import cross_section, maturity, predict, select
from src.forward_paper import atomic_json_dump

ROOT = Path("research_ledger")
PUBLIC = Path("web/public/data/lab.json")


def read(path):
    return Path(path).read_bytes()


def load(path):
    return json.loads(read(path))


def save(path, data):
    if path.exists():
        raise ValueError("Immutable ledger entry already exists")
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, allow_nan=False, separators=(",",":"), sort_keys=True)+"\n")


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def resolve(record, prices):
    i = prices.index.get_loc(pd.Timestamp(record["as_of"]))
    if len(prices) <= i+21:
        return None
    raw = pd.DataFrame.from_dict(record["features"], orient="index")
    target = prices.iloc[i+21]/prices.iloc[i+1]-1
    residual, matrix = maturity(raw, target)
    scores = pd.DataFrame.from_dict(record["scores"], orient="index")
    ic = {k:float(scores[k].corr(residual, method="spearman")) for k in scores}
    return dict(as_of=record["as_of"], entry=str(prices.index[i+1].date()),
                end=str(prices.index[i+21].date()), observations=len(residual),
                labels=target.reindex(residual.index).to_dict(), ic=ic, matrix=matrix.tolist())


def account(previous, pending, prices, today):
    """Mark holdings daily. Skip orders if the scheduled execution close was missed."""
    if previous is None:
        return dict(nav=100000., positions={}, cash=100000., rebalance=None,
                    date=today, cost=0., benchmark=100000., status="waiting for execution")
    last = pd.Timestamp(previous["date"])
    span = prices.loc[last:]
    if span.index[0] != last or len(span)<2:
        raise ValueError("Missing previous portfolio mark")
    growth = span.iloc[-1]/span.iloc[0]
    if not all(np.isfinite(growth.get(t,np.nan)) and growth[t]>0 for t in [*previous["positions"],"SPY"]):
        raise ValueError("Held asset cannot be marked")
    values = {t:float(v*growth[t]) for t,v in previous["positions"].items()}
    cash = previous["cash"]
    nav = sum(values.values()) + cash
    benchmark = float(previous["benchmark"]*growth.SPY)
    rebalanced = previous["rebalance"]
    cost = 0.
    status = "marked" if len(span)==2 else "gap, no retroactive trades"
    if pending and len(span)==2:
        if not all(prices.iloc[-1].get(t,0)>0 for t in pending):
            raise ValueError("Unpriced entry")
        after = nav
        for _ in range(10):
            after = nav - .001*sum(abs(after*pending.get(t,0)-values.get(t,0))
                                   for t in pending.keys() | values.keys())
        cost, nav, cash = nav-after, after, 0.
        values = {t:nav*w for t,w in pending.items()}
        rebalanced, status = today, "rebalanced"
    return dict(date=today, nav=nav, benchmark=benchmark, positions=values,
                cash=cash, cost=cost, rebalance=rebalanced, status=status)


def capture(prices, score, model, now):
    close = prices.index[-1]
    date = str(close.date())
    snapshot = ROOT/"signals"/f"{date}.json"
    if snapshot.exists():
        print("Already captured", date)
        return
    if (now.date()-close.date()).days > 3 or (now.date()!=close.date() and now.weekday()<5 and now.hour>=9):
        print("Stale close. No new forecast.")
        return
    old = load(PUBLIC) if PUBLIC.exists() else None
    if old and (date <= old["date"] or old["model"] != model):
        raise ValueError("Out of order or unexpected model")
    history = load("lab/seed.json")
    if history[-1][0] >= date:
        raise ValueError("Seed overlaps forecast")
    evaluated = []
    for path in sorted((ROOT/"signals").glob("*.json")):
        dest = ROOT/"outcomes"/path.name
        if not dest.exists():
            outcome = resolve(load(path),prices)
            if outcome is None:
                continue
            save(dest, dict(**outcome, signal_hash=sha(path), recorded=date))
        outcome = load(dest)
        if outcome["signal_hash"] != sha(path):
            raise ValueError("Prediction hash changed")
        evaluated.append(outcome)
        history.append((outcome["recorded"],outcome["matrix"]))
    frozen = score(close).set_index("ticker").score
    frame = cross_section(prices)
    frame = frame.loc[frame.index.intersection(frozen.index)]
    if len(frame)<400:
        raise ValueError("Insufficient feature breadth")
    scores, weights = predict(frame,history,close)
    scores["momentum"] = frame.momentum
    scores["rsi"] = -frame.rsi14
    scores["core"] = frozen.reindex(frame.index)
    week = close.strftime("%G-W%V")
    weekly = ROOT/"generations"/f"{week}.json"
    if not weekly.exists():
        past = sorted((ROOT/"generations").glob("*.json"))
        gen = search([h for h in history if h[0]<date], load(past[-1]) if past else None)
        save(weekly, dict(**gen, date=date))
    generation = load(weekly)
    scores["search"] = candidate(frame, [h for h in history if h[0]<date], generation)
    evidence = load("lab/evidence.json")
    agents = review(scores,frame,prices,evaluated,generation,evidence)
    # Use previously filed SIC for a cap where available. Unknowns stay visible.
    filings = pd.read_csv("data/ai_buildout/sic_history.csv")
    filings = filings.loc[filings.filing_date < date].dropna(subset=["sic"])
    latest = filings.sort_values("filing_date").drop_duplicates("ticker",keep="last")
    groups = {row.ticker:str(int(row.sic)//100) for row in latest.itertuples()}
    accounts, orders = {}, {}
    for key in scores:
        a = account(old["accounts"][key] if old else None, old["orders"].get(key) if old else None,
                    prices,date)
        accounts[key] = a
        if not a["rebalance"] or len(prices.loc[pd.Timestamp(a["rebalance"]):])>=10:
            orders[key] = select(scores[key], groups)
    payload = dict(as_of=date, recorded_at=now.isoformat(), model=model,
                   eligible=len(frozen), frozen=frozen.to_dict(), coefficients=weights,
                   features=frame.to_dict("index"), scores=scores.to_dict("index"),
                   accounts=accounts, orders=orders, generation=sha(weekly),
                   seed=sha("lab/seed.json"), agents=agents)
    save(snapshot,payload)
    summary = dict(date=date, model=model, recorded_at=now.isoformat(), eligible=len(frozen),
                   matched=len(frame), grouped=len(frame.index.intersection(groups)), forecasts=len(list((ROOT/"signals").glob("*.json"))),
                   resolved=len(evaluated), accounts=accounts, orders=orders, agents=agents,
                   trials=len(generation["trials"]), last_trials=generation["trials"][-4:],
                   latest_ic=evaluated[-1]["ic"] if evaluated else None, hash=sha(snapshot))
    atomic_json_dump(summary, PUBLIC)
    print("LEDGER",date,len(frozen),len(frame),len(evaluated),flush=True)
