import pandas as pd
import numpy as np
import pytest
from followup.rd import legs, study, supplement, coverage, adjusted, RISK
from followup.agents import propose


def test_never_turn_missing_payout_into_zero():
    p=pd.DataFrame(dict(date=[1,1],rnd=[5,4],assets=10,market_cap=100,buybacks=[np.nan,0],dividends=1,member_count=4))
    _,b=legs(p)
    assert pd.isna(b.iloc[0]) and pd.notna(b.iloc[1])
    assert coverage(p,b.notna())==.25


def test_only_contiguous_and_released():
    f=pd.DataFrame(dict(start=pd.date_range("2017-01-01",periods=4,freq="QS"),
                        end=pd.date_range("2017-03-31",periods=4,freq="QE"),
                        ticker="A",field="rnd",kind="quarter",val=2.))
    f["filed"]=f.end+pd.Timedelta(days=30)
    p=pd.DataFrame(dict(date=pd.date_range("2018-01-30",periods=3),ticker="A",rnd=[np.nan,np.nan,4.]))
    wide,n=supplement(p,f)
    assert n["rnd"]==1 and pd.isna(wide.rnd.iloc[0]) and list(wide.rnd.iloc[1:])==[8.,4.]
    f.loc[2,"start"]+=pd.Timedelta(days=1)
    assert supplement(p,f)[0].rnd.isna().sum()==2


def panel():
    rng=np.random.default_rng(7)
    d=pd.date_range("2014-01-31",periods=51,freq="ME").repeat(60)
    p=pd.DataFrame(dict(date=d,ticker=np.tile(np.arange(60),51),exit_date=d+pd.Timedelta(days=30),sector="a",member_count=100))
    for k in RISK+"assets rnd buybacks dividends market_cap net_income cfo cash current_liabilities gross_profit revenue capex prev_liabilities prev_assets liabilities".split():
        p[k]=rng.uniform(1,10,len(p))
    p["fwd"]=p.cfo/p.assets+rng.normal(size=len(p))
    return p


def test_agent_selection_is_blind_to_later_labels():
    p=panel()
    before=propose(p,adjusted)
    p.loc[p.date.dt.year>=2017,"fwd"]*=-1
    after=propose(p,adjusted)
    assert len(before["trials"])==30
    def picks(r):
        return [(x["pair"],x["form"],x["fitness"]) for x in r["trials"] if x["status"]=="evaluated"]
    assert picks(before) and picks(before)==picks(after)
    p.loc[0,"exit_date"]=pd.Timestamp("2020-01-01")
    with pytest.raises(ValueError):
        propose(p,adjusted)


def test_missing_exit_skips_month_without_changing_coverage():
    p=panel()
    p.loc[0,"fwd"]=np.nan
    r=study(p)
    assert r["coverage"]==pytest.approx(.6) and r["missing_exits"]==1
    assert len(r["skipped"])==1 and r["statistics"]["combo"]["months"]==50

def test_ytd_bridge_no_backdating_or_prior_period_overlap():
    from followup.rd import trailing
    f=pd.DataFrame(dict(ticker="A",field="rnd",kind=["annual","ytd9","ytd9"],val=[100.,80.,92.],
                        start=pd.to_datetime(["2016-01-01","2016-01-01","2017-01-01"]),
                        end=pd.to_datetime(["2016-12-31","2016-09-30","2017-09-30"]),
                        filed=pd.to_datetime(["2017-02-01","2017-12-12","2017-10-31"])))
    r=trailing(f).sort_values("end").iloc[-1]
    assert r.val==112 and r.filed==pd.Timestamp("2017-12-12")
    f.loc[2,"start"]+=pd.Timedelta(days=1)
    assert pd.Timestamp("2017-09-30") not in set(trailing(f).end)
