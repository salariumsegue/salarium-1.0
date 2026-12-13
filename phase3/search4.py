"""Genetic programming over ranked, pre-decision inputs. No generated code execution."""
from random import Random
import numpy as np
import pandas as pd
from phase3.models import BASE, residual, split

OPS={"min":np.minimum,"max":np.maximum,"product":np.multiply,"gap":np.subtract,"blend":lambda a,b:(a+b)/2}
MOTIVES={"cash_return":"Cash generation can finance investment internally.",
         "investment":"Capital spending can strain firms with weak operating margins.",
         "solvency":"Balance-sheet strength may cushion financing shocks."}


def evaluate(tree,g):
    if isinstance(tree,str):
        if tree not in BASE:
            raise ValueError("Unavailable input")
        return g[tree].to_numpy()
    op,a,b=tree
    return OPS[op](evaluate(a,g),evaluate(b,g))


def evolve(train,driver,seed):
    rng=Random(seed)
    def mutate(parent):
        return (rng.choice(list(OPS)),parent,rng.choice(BASE))
    trials={}
    groups=list(train.groupby("date"))
    # Penalize instability across training months. Never rank by test metrics.
    ys=[residual(g,g.fwd) for _,g in groups]
    xmat=[np.column_stack([g[BASE].to_numpy(),y]) for (_,g),y in zip(groups,ys)]
    parents=[driver]
    for _ in range(3):
        batch=sorted(set(mutate(rng.choice(parents)) for j in range(18))-set(trials),key=str)
        if not batch:
            break
        monthly=[]
        for (_,g),a in zip(groups,xmat):
            v=pd.DataFrame({j:evaluate(t,g) for j,t in enumerate(batch)},index=g.index)
            z=residual(g,v)
            y=a[:,-1]
            den=np.linalg.norm(z,axis=0)*np.linalg.norm(y)
            monthly.append(np.divide(y@z,den,out=np.zeros(len(batch)),where=den>1e-10))
        for t,vals in zip(batch,np.asarray(monthly).T):
            trials[t]=float(np.mean(vals)-.2*np.std(vals))
        parents=sorted(trials,key=trials.get,reverse=True)[:4]
    return parents[0],trials


def discover(sample,seed):
    rows=[]
    for year in range(2015,2020):
        train,test=split(sample,year)
        def complete(p):
            return p[(p.groupby("date").ticker.transform("size")>=50)&
                     p.fwd.notna().groupby(p.date).transform("all")]
        train,test=complete(train),complete(test)
        if train.date.nunique()<24 or test.date.nunique()<6:
            continue
        for i,(driver,reason) in enumerate(MOTIVES.items()):
            tree,trials=evolve(train,driver,seed+year*10+i)
            scores=[]
            for date,g in test.groupby("date"):
                z=residual(g,pd.Series(evaluate(tree,g),index=g.index))
                y=residual(g,g.fwd)
                if min(z.std(),y.std())>1e-9:
                    scores.append(float(np.corrcoef(z,y)[0,1]))
            rows.append(dict(year=year,mechanism=driver,reason=reason,formula=tree,
                             last_exit=str(train.exit_date.max().date()),months=len(scores),
                             mean_ic=float(np.mean(scores)) if scores else None,
                             trials=[[k,round(v,8)] for k,v in trials.items()]))
    return dict(seed=seed,folds=rows,attempts=sum(len(r["trials"]) for r in rows),promotion=False)

