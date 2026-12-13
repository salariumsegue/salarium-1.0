from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from phase3.track import check, errors
from phase3.search4 import evaluate, evolve, BASE
from phase3.archive4 import audit


def test_append_and_late_settlement():
    old={"d":dict(prediction="a",source="b",outcome=None)}
    now=deepcopy(old)
    now["d"]["outcome"]="c"
    check(old,now)
    for new in [{},old,{"d":dict(prediction="x",source="b",outcome="c")}]:
        with pytest.raises(ValueError):
            check(now,new)


def test_known_forward_error():
    from lab.study import CONTROLS
    rng=np.random.default_rng(13)
    names=list(map(str,range(160)))
    panel={k:{"adaptive":float(i),"core":-float(i)} for i,k in enumerate(names)}
    features={k:dict(zip(CONTROLS,rng.normal(size=4))) for k in names}
    outcome=dict(returns={k:float(i) for i,k in enumerate(names)},loss=dict(adaptive=0,core=4))
    report=errors(dict(panel=panel),dict(features=features),outcome)
    assert report["hit"]=={"adaptive":1.0,"core":0.0}
    outcome["loss"]["core"]=2
    with pytest.raises(ValueError):
        errors(dict(panel=panel),dict(features=features),outcome)


def test_no_outcome_term_and_deterministic_search():
    rng=np.random.default_rng(9)
    from phase3.models import CONTROLS
    g=pd.DataFrame({k:rng.random(150) for k in BASE+CONTROLS+["fwd"]})
    g["sector"]="single"
    g["date"]=np.repeat([1,2,3],50)
    with pytest.raises(ValueError):
        evaluate(("min","fwd","risk"),g)
    a=evolve(g,"investment",1)
    assert a==evolve(g,"investment",1) and len(a[1])>10


def test_recycled_tickers_and_carries_excluded():
    x=pd.DataFrame(dict(ticker=["X-201802","X","Y","Y"],date=["2018-01-01","2018-01-02"]*2,
                        source=["a","b","carried-patch","a"],adj_close=[1,2,3,4]))
    m=pd.DataFrame(dict(ticker=["X","Y"],start="2017-01-01",end="2019-01-01"))
    raw=pd.DataFrame(dict(ticker=["Y"],date=pd.to_datetime(["2018-01-02"]),close=[4]))
    rows=audit(x,m,raw,{"X","Y"})
    assert list(rows)==["Y"] and rows["Y"]["rows"]==1 and rows["Y"]["agreement"] is None


def test_treasury_uses_previous_observation_only():
    from phase3.context4 import slope
    d=pd.bdate_range("2017-01-02",periods=70)
    r=pd.DataFrame({"Date":d,"2 Yr":1.,"10 Yr":np.arange(len(d),dtype=float)})
    r.loc[69,"10 Yr"]=-10
    flags=slope(pd.Series([d[-1],d[-1]+pd.Timedelta(days=1),d[-1]+pd.Timedelta(days=10)]),r)
    assert not flags.iloc[0] and flags.iloc[1] and pd.isna(flags.iloc[2])
