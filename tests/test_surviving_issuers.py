from types import SimpleNamespace
import pandas as pd
from phase3.recovery import repair


def sample():
    m=pd.DataFrame([
        ["HCP","2008-03-31","2019-11-05"],["PEAK","2019-11-05","2024-03-04"],["DOC","2024-03-04",""],
        ["HRS","1996-01-02","1999-11-08"],["HRS","2008-09-22","2019-06-01"],["LHX","2019-06-01",""],
        ["UTX","1996-01-02","2020-04-03"],["RTX","2020-04-03",""],
        ["ARNC","1996-01-02","2020-04-06"],["HWM","2020-04-06",""],
        ["RTN","2010-01-01","2020-04-06"],["LLL","2010-01-01","2019-07-01"]
    ],columns=["ticker","start","end"])
    dates=pd.to_datetime(["2015-01-05","2018-12-31","2019-06-10","2019-12-31"])
    p=pd.DataFrame(dict(DOC=[20.,27.93,30.,34.47],LHX=5.,RTX=3.,HWM=4.),index=dates)
    i=pd.DataFrame(dict(ticker=list(p),cik=[765880,202058,101829,4281]))
    return SimpleNamespace(prices=p,closes=p.copy(),volume=p.copy(),split_after=p.copy(),membership=m,cik=i)


def test_only_continuing_issuers():
    inp=sample()
    r=repair(inp)
    assert set(r["symbols"])=={"HCP","PEAK","UTX","HRS","ARNC"}
    assert set(r["unresolved"])=={"RTN","LLL"}
    assert inp.membership.loc[inp.membership.ticker=="LHX","start"].item()=="2019-07-01"
    assert pd.isna(inp.prices.ARNC.iloc[0])


def test_recycled_and_wrong_cik_fail_closed():
    inp=sample()
    inp.closes.loc[pd.Timestamp("2019-12-31"),"DOC"]=22.
    inp.cik.loc[inp.cik.ticker=="LHX","cik"]=101829
    r=repair(inp)
    assert set(r["withheld"])=={"PEAK","HCP","HRS"}
    assert inp.membership.loc[inp.membership.ticker=="LHX","start"].item()=="2019-06-01"
