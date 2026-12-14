"""Reconcile the two recorded endpoints and implement OIL-02."""
import numpy as np
import pandas as pd
import json
from pathlib import Path


def interval(account):
    first,last=account["observations"][:2]
    if (first["date"],last["date"])!=("2026-10-06","2026-12-11"):
        raise ValueError("Unexpected opening history")
    # End holdings minus signed execution amounts reconstruct pre-trade values.
    marked={h["ticker"]:h["value"] for h in last["holdings"]}
    for t in last["trades"]:
        k=t["ticker"]
        marked[k]=marked.get(k,0)-t["dollars"]
    profit={h["ticker"]:marked.get(h["ticker"],0)-h["value"] for h in first["holdings"]}
    cost=first["cost"]+last["cost"]
    if abs(100000+sum(profit.values())-cost-last["nav"])>.01:
        raise ValueError("Unreconciled ledger")
    return dict(nav=last["nav"],pnl=profit,cost=cost)


def core(p):
    a={v["key"]:interval(v) for v in p["portfolios"]}
    c=a["core"]
    benchmark=p["benchmark"][1]["nav"]
    if p["benchmark"][1]["date"]!="2026-12-11":
        raise ValueError("Benchmark mismatch")
    cash=c["pnl"]["BIL"]
    equity=sum(c["pnl"].values())-cash
    spy=benchmark/p["benchmark"][0]["nav"]-1
    initial=p["benchmark"][0]["nav"]
    matched=initial+.75*initial*spy+cash
    return dict(accounts=a,benchmark=benchmark,core_gap=c["nav"]-benchmark,
                cash_vs_spy=matched-benchmark,stocks_vs_spy=equity-.75*initial*spy,
                rebalance_drag=c["nav"]-initial-cash-equity,
                oil_vs_cash_before_exit_cost=a["oil"]["pnl"]["USO"]-.8*cash)


def simulate(prices,target):
    target=np.array(target)
    w=target.copy()
    levels=[1/1.001]
    ret=prices.pct_change(fill_method=None)
    for i in range(1,len(ret)):
        values=w*(1+ret.iloc[i].to_numpy())
        total=values.sum()
        w=values/total
        wealth=levels[-1]*total
        if ret.index[i].month!=ret.index[i-1].month:
            after=wealth
            for _ in range(8):
                after=wealth-.001*np.abs(target*after-w*wealth).sum()
            w=target.copy()
            wealth=after
        levels.append(wealth)
    x=np.array(levels)
    return dict(cagr=float(x[-1]**(365.25/(prices.index[-1]-prices.index[0]).days)-1),
                drawdown=float((x/np.maximum.accumulate(np.maximum(x,1))-1).min())),x[1:]/x[:-1]-1


def oil(data):
    d=data.pivot(index="date",columns="ticker",values="adj_close").sort_index()
    d=d.loc["2008":"2019",["SPY","BIL","USO"]].dropna(subset=["SPY"])
    d=d.loc[d.dropna().index[0]:]
    if d.isna().any().any() or (d<=0).any().any() or len(d)<2900:
        raise ValueError("Incomplete proxy prices")
    metrics,returns={},{}
    for k,t in dict(oil=[.6,.2,.2],cash=[.6,.4,0],core_proxy=[.75,.25,0]).items():
        metrics[k],returns[k]=simulate(d,t)
    market=d.SPY.pct_change().values[1:]
    tail=market<=np.quantile(market,.05)
    diff=returns["oil"]-returns["cash"]
    rng=np.random.default_rng(42)
    means=[]
    for _ in range(2000):
        blocks=rng.integers(0,len(diff)-20,size=(len(diff)+20)//21)
        idx=(blocks[:,None]+np.arange(21)).ravel()[:len(diff)]
        means.append(diff[idx[tail[idx]]].mean())
    ci=np.quantile(means,[.025,.975]).tolist()
    x,y=metrics["oil"],metrics["cash"]
    return dict(start=str(d.index.min().date()),end=str(d.index.max().date()),sessions=len(d),
                tail_days=int(tail.sum()),tail_bp=float(diff[tail].mean()*10000),interval_bp=[v*10000 for v in ci],
                metrics=metrics,advance=bool(ci[0]>0 and x["drawdown"]>y["drawdown"] and x["cagr"]>=y["cagr"]))


if __name__=="__main__":
    r=core(json.loads(Path("web/public/data/paper_portfolios.json").read_text()))
    r["oil_protocol"]=oil(pd.read_csv("reports/experiments/crisis_diversifier_proxy_prices.csv",parse_dates=["date"]))
    print("OIL02",r["oil_protocol"])
    Path("audits/attribution.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
