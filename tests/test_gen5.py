import numpy as np
import pandas as pd
from lab.discovery.frontier import IDEAS, peers, readiness
from lab.discovery.generator import propose
from lab.discovery.panel import price_features


def test_peer_group_requires_three_observed_values():
    p=pd.DataFrame(dict(date=[1]*6,industry=[1,1,1,2,2,2]))
    x=peers(pd.Series([1,2,3,100,200,np.nan]),p)
    assert x.iloc[2]==.5 and x.iloc[3:].isna().all()


def test_discovery_budget_and_duplicate_guard():
    a=propose([],{},5,10,set(IDEAS))
    b=propose(a,{},6,10,set(IDEAS))
    assert len(a)==10 and b
    assert not {x["id"] for x in a}.intersection(x["id"] for x in b)


def test_constant_and_missing_scores_do_not_count():
    p=pd.DataFrame(dict(date=np.repeat(range(3),50),research_growth=np.tile(np.arange(50.),3)))
    p.loc[p.date==1,"research_growth"]=1
    p.loc[100,"research_growth"]=np.nan
    assert readiness(p)["research_growth"]==1


def test_rehearsal_never_builds_forward_labels():
    from types import SimpleNamespace
    x=pd.DataFrame({"SPY":np.linspace(100,200,320)},index=pd.bdate_range("2015-01-01",periods=320))
    d=x.index[270]
    panel=price_features(SimpleNamespace(prices=x,closes=x,volume=x),[d],labels=False)
    assert panel[d].fwd.isna().all() and panel[d].exit_date.iloc[0]==x.index[292]
