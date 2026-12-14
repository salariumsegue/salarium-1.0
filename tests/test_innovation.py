import pandas as pd
import numpy as np
import pytest
from innovation.collect import extract
from innovation.research import annual,states,pilot
from innovation.mechanisms import discover,DRIVERS,TARGETS


def test_explicit_zero_not_inferred():
    assert states(pd.Series([None,0,1,-2]))==dict(unreported=1,explicit_zero=1,positive=1,negative=1)
    item=dict(start="2015-01-01",end="2015-12-31",filed="2016-02-01",val=0,accn="aa",form="10-K")
    data={"cik":1,"facts":{"us-gaap":{"PaymentsOfDividendsCommonStock":{"units":{"USD":[item,
        {**item,"filed":"2020-02-01"},{**item,"val":None}]}}}}}
    rows=extract(data,"A",1)
    assert len(rows)==1 and rows[0][-2]==0
    with pytest.raises(ValueError):
        extract(data,"A",2)


def test_snapshot_and_patent_denominator():
    f=pd.DataFrame(dict(ticker=["IBM","PFE","AMD"],field="rnd",kind="annual",
        start=pd.Timestamp("2015-01-01"),end=pd.Timestamp("2015-12-31"),
        filed=pd.to_datetime(["2016-06-29","2016-06-30","2016-03-01"]),val=[1e9,1e9,0]))
    p=pilot(annual(f))
    assert p["matched"]==1 and p["median"]==8023
    assert p["issuers"]["AMD"]["grants_per_billion"] is None


def test_later_outcomes_cannot_select_rules():
    rng=np.random.default_rng(4)
    x=pd.DataFrame({k:rng.normal(size=1600) for k in DRIVERS})
    x["year"]=np.repeat(range(2010,2018),200)
    for k in TARGETS:
        x[k]=x.cfo+x.rnd+rng.normal(size=len(x))
    a=discover(x)
    x.loc[x.year>=2016,TARGETS]*=-1
    b=discover(x)
    assert a and [r["terms"] for r in a]==[r["terms"] for r in b]
    assert any(r["status"]!=s["status"] for r,s in zip(a,b))
