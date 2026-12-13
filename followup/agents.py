"""Generate conditional hypotheses by pairing independent economic channels."""
import itertools
import numpy as np
import pandas as pd

THESES={
 "conversion":"Profits backed by cash should be less vulnerable to earnings reversals.",
 "liquidity":"A liquid buffer should reduce forced refinancing.",
 "pricing":"High gross margins should cushion cost shocks.",
 "discipline":"Internal cash after capital investment should reduce dependence on outside funding.",
 "liability_reduction":"Falling liabilities relative to assets should reduce financial pressure."
}


def channels(p):
    assets=p.assets.where(p.assets>0)
    return pd.DataFrame({
        "conversion":(p.cfo-p.net_income)/assets,
        "liquidity":p.cash/p.current_liabilities.where(p.current_liabilities>0),
        "pricing":p.gross_profit/p.revenue.where(p.revenue>0),
        "discipline":(p.cfo-p.capex)/assets,
        "liability_reduction":p.prev_liabilities/p.prev_assets.where(p.prev_assets>0)-p.liabilities/assets
    }).replace([np.inf,-np.inf],np.nan)


def propose(p,adjusted):
    from followup.rd import RISK, END
    if not (p.exit_date<END).all():
        raise ValueError("Unsealed development rows required")
    factors=channels(p)
    cut=pd.Timestamp("2017-01-01")
    trials=[]
    selected=[]
    for left,right in itertools.combinations(THESES,2):
        cols=[left,right]
        g=p.join(factors[cols]).dropna(subset=cols+RISK+["sector"])
        g=g[g.groupby(["date","sector"]).ticker.transform("size")>=5]
        def evaluate(frame,forms,columns):
            series={k:[] for k in forms}
            for _,x in frame.groupby("date"):
                if len(x)<50 or x.fwd.isna().any():
                    continue
                ranks=x[columns].rank(pct=True)
                scores={"both":ranks.min(axis=1),"either":ranks.max(axis=1),"balance":ranks.mean(axis=1)}
                v=pd.DataFrame({k:scores[k] for k in forms})
                v["fwd"]=x.fwd
                z=adjusted(x,v)
                for i,k in enumerate(forms):
                    if min(z[:,i].std(),z[:,-1].std())>1e-9:
                        series[k].append(float(np.corrcoef(z[:,i],z[:,-1])[0,1]))
            return series
        training=evaluate(g[g.exit_date<cut],["both","either","balance"],cols)
        candidates=[]
        for form,values in training.items():
            fitness=float(np.mean(values)-np.std(values)/np.sqrt(len(values))) if len(values)>=24 else None
            item=dict(pair=cols,form=form,training_months=len(values),fitness=fitness,status="insufficient" if fitness is None else "rejected")
            trials.append(item)
            if fitness is not None and fitness>0:
                candidates.append(item)
        if candidates:
            best=max(candidates,key=lambda r:r["fitness"])
            selected.append((best,g))
    # Do not let the strongest mechanism monopolize the slate.
    used=set()
    for item,g in sorted(selected,key=lambda row:-row[0]["fitness"]):
        if used.intersection(item["pair"]):
            continue
        used.update(item["pair"])
        form=item["form"]
        values=evaluate(g[g.date>=cut],[form],item["pair"])[form]
        item.update(status="evaluated" if len(values)>=12 else "inconclusive",
                    rationale=" ".join(THESES[x] for x in item["pair"]),months=len(values),
                    later_ic=float(np.mean(values)) if len(values)>=12 else None)
    return dict(trials=trials,mechanisms=THESES,training_exit_before=str(cut.date()),
                evaluation="2017–2019 development only",promotion=False)
