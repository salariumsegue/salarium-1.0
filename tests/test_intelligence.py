import numpy as np
import pandas as pd
import pytest
from types import SimpleNamespace
from lab.discovery.panel import price_features, _quarter_features
from lab.discovery.altdata import insider_features
from lab.discovery.adversary import long_short
from phase3.models import residual, split, hypotheses, CONTROLS, BASE


def test_window_and_missing_exit():
    dates = pd.bdate_range(end="2020-01-15",periods=300)
    p = pd.DataFrame({"SPY":np.arange(300)+100.,"X":100.},index=dates)
    p.iloc[-1,1]=np.nan
    d=dates[-23]
    frame=price_features(SimpleNamespace(prices=p,closes=p,volume=p),[d])[d]
    assert pd.isna(frame.loc["X","fwd"])
    assert (frame.exit_date==dates[-1]).all()
    with pytest.raises(ValueError):
        split(frame,2019)


def test_late_quarter():
    q=pd.DataFrame(dict(ticker="A",kind="quarter",field="net_income",val=range(6),
                        end=pd.date_range("2018-06-30",periods=6,freq="QE")))
    q["filed"]=q.end+pd.Timedelta(days=32)
    k=pd.DataFrame({"ticker":["A"],"date":[pd.Timestamp("2019-12-02")]})
    assert _quarter_features(q,k,0).net_income_q1.iloc[0]==4
    q.loc[4,"filed"]=pd.Timestamp("2020-01-02")
    assert pd.isna(_quarter_features(q,k,0).net_income_q1.iloc[0])


def test_no_future_insider_coverage():
    t=pd.DataFrame([dict(ticker="A",filed=pd.Timestamp("2020-01-02"),value=1,owner="owner",code="P")])
    k=pd.DataFrame({"ticker":["A"],"date":[pd.Timestamp("2019-12-02")]})
    assert insider_features(t,k,0).isna().all().all()


def test_cost_gate_does_not_reselect_after_missing_quote():
    panel=pd.DataFrame(dict(date="2019-04-30",ticker=range(100),fwd=.1))
    score=pd.Series(range(100))
    assert len(long_short(score,panel,25))==1
    panel.loc[99,"fwd"]=np.nan
    assert long_short(score,panel,25).empty


def test_sector_and_fold_isolation():
    rng=np.random.default_rng(17)
    g=pd.DataFrame(rng.normal(size=(120,len(BASE+CONTROLS))),columns=BASE+CONTROLS)
    g["sector"]=["one","two","three"]*40
    g["date"]=pd.to_datetime(["2016-01-30","2016-12-30","2017-01-31"]*40)
    g["exit_date"]=g.date+pd.Timedelta(days=33)
    g["target"]=rng.normal(size=120)
    error=pd.Series(residual(g,g.target))
    assert error.groupby(g.sector).mean().abs().max()<1e-10
    tr,_=split(g,2017)
    assert tr.exit_date.max()<pd.Timestamp("2017-01-01")
    g.loc[g.exit_date.dt.year==2017,"target"]=-1000
    assert hypotheses(tr)==hypotheses(split(g,2017)[0])


def test_interval_guards():
    from phase3.models import interval
    assert interval([1.]*30) is None
    assert interval(range(10)) is None
    low,high=interval([-.025,.025]*25)
    assert low < 0 < high


def test_replay_preserves_archived_bytes_and_rejects_changed_trials(tmp_path):
    from phase3.models import record_search

    path = tmp_path / "generation.json"
    fold = dict(mean_ic=.03, formula="x", trials=[["x", .01]], months=7)
    base = dict(folds=[fold], attempts=1)
    assert record_search(path, base) == base
    old = path.read_bytes()
    changed = dict(fold, mean_ic=.03 + 5e-17)
    assert record_search(path, dict(base, folds=[changed])) == base
    for edit in (dict(mean_ic=.03000000001), dict(formula="y"), dict(months=8),
                 dict(trials=[["x", .01 + 1e-17]]), dict(mean_ic=None)):
        with pytest.raises(ValueError):
            record_search(path, dict(base, folds=[dict(changed, **edit)]))
    with pytest.raises(ValueError):
        record_search(path, dict(base, attempts=2))
    assert path.read_bytes() == old
    path = tmp_path / "sign.json"
    record_search(path, dict(folds=[dict(mean_ic=1e-18)]))
    with pytest.raises(ValueError):
        record_search(path, dict(folds=[dict(mean_ic=-1e-18)]))
