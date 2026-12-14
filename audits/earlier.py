"""Fit only annual operating transitions that were known by June 2014."""
import pandas as pd
import json
from innovation.research import annual, transitions, ROOT
from innovation.mechanisms import discover, TARGETS
from lab.discovery.panel import load_inputs
from lab.discovery.run import MEMBERSHIP


def fit(facts,members):
    a=annual(facts[facts.filed<pd.Timestamp("2014-07-01")])
    p=transitions(a,members)
    paths=discover(p[p.year<=2012])
    result={}
    for target in TARGETS:
        pool=[h for h in paths if h["target"]==target]
        if pool:
            winner=max(pool,key=lambda h:abs(h["training"]["mean"]))
            result[target]={k:winner[k] for k in ["terms","training"]}
    return result


if __name__=="__main__":
    x=load_inputs(ROOT,MEMBERSHIP)
    print("EARLY",json.dumps(fit(x.facts,x.membership)))
