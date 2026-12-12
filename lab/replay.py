"""Research-only walk forward. Run with a local daily-return cache and adjusted SPY."""
from pathlib import Path
import json
import math
import sys
import numpy as np
import pandas as pd
from lab.learning import FEATURES, MODELS, cross_section, design, maturity, predict, select


def hac(series):
    x = np.asarray(series)
    e = x-x.mean()
    variance = e@e + 2*sum((1-k/5)*(e[k:]@e[:-k]) for k in range(1,5))
    se = np.sqrt(max(0.,variance))/len(e)
    return dict(mean=float(x.mean()), se=float(se), low=float(x.mean()-1.96*se),
                high=float(x.mean()+1.96*se))


def summarize(rows, bps):
    r = np.array([(1+g)*(1-t*bps/10000)-1 for g,t,ic in rows])
    wealth = np.r_[1., (1+r).cumprod()]
    return dict(annual=float(wealth[-1]**(25.2/len(rows))-1),
                sharpe=float(r.mean()/r.std(ddof=1)*np.sqrt(25.2)),
                drawdown=float((wealth/np.maximum.accumulate(wealth)-1).min()),
                observations=len(rows), ic=hac([z[2] for z in rows]))


def replay(cache, spy):
    returns = pd.read_pickle(cache)
    raw = pd.read_csv(spy, parse_dates=["date"]).query("ticker=='SPY'").set_index("date")
    # Reconstruct price relatives only. Keep any missing session missing.
    prices = (1+returns).cumprod()
    prices["SPY"] = raw.adj_close
    prices = prices.loc["2018-01-02":"2026-06-18"]
    if not prices.index.equals(raw.loc[prices.index[0]:prices.index[-1]].index):
        raise ValueError("Calendar mismatch")
    skipped = []
    history, runs, held, dates, archive = [], {}, {}, [], []
    first = prices.index.get_loc("2021-01-04")
    for i in range(first-((first-252)//10)*10, len(prices)-21, 10):
        date = prices.index[i]
        frame = cross_section(prices.iloc[:i+1])
        # Only the training routine can access dated sufficient statistics.
        scores = predict(frame, history, date)[0] if i >= first else None
        y = prices.iloc[i+21]/prices.iloc[i+1]-1
        residual, matrix = maturity(frame, y)
        history.append((str(prices.index[i+21].date()), matrix))
        if scores is None:
            continue
        dates.append(str(date.date()))
        scores["momentum"] = frame.momentum
        scores["rsi"] = -frame.rsi14
        scores["short"] = frame.trend
        future = prices.iloc[i+11]/prices.iloc[i+1]-1
        _, x = design(frame)
        archive.append((date, pd.DataFrame(x,index=frame.index,columns=FEATURES),residual,future))
        for name in scores:
            weights = select(scores[name])
            for t in list(weights):
                if pd.isna(prices.iloc[i+1][t]):
                    skipped.append([str(date.date()), name, t])
                    del weights[t]
            prior = held.get(name, {})
            turnover = sum(abs(weights.get(t,0)-prior.get(t,0)) for t in prior.keys()|weights.keys())
            payoff = pd.Series(weights)*(1+future.reindex(list(weights)))
            cash = 1-len(weights)*.05
            if not np.isfinite(payoff).all():
                raise ValueError(f"Missing return on {date}, {name}")
            held[name] = (payoff/(payoff.sum()+cash)).to_dict()
            ic = scores[name].corr(residual,method="spearman")
            runs.setdefault(name, []).append((float(payoff.sum()+cash-1),float(turnover),float(ic)))
    report = {"unfilled":skipped,"start":dates[0], "last_signal":dates[-1], "periods":len(dates),
              "last_exit":str(prices.index[i+11].date()), "models":{}}
    for name, records in runs.items():
        report["models"][name] = {str(b):summarize(records,b) for b in (10,25,50)}
        report["models"][name]["recent"] = summarize([r for d,r in zip(dates,records) if d>="2024"],10)
    # Use text for transparent provenance and portable git storage.
    Path("lab/seed.json").write_text(json.dumps([[d,m.round(9).tolist()] for d,m in history],
                                               allow_nan=False,separators=(",",":"))+"\n")
    Path("web/public/data/challengers.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("REPLAY",dates[0],dates[-1],len(dates))
    for name,r in report["models"].items():
        print(name, r["10"])
    return archive


if __name__ == "__main__":
    replay(*sys.argv[1:])
