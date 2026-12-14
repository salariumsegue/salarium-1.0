import json
from pathlib import Path
import pandas as pd
import pytest
from lab.discovery.frontier import EARLY,RULES,vintage,path_score
from audits.attribution import oil,core


def test_oil_protocol_and_ledger_identity():
    observed=core(json.loads(Path("web/public/data/paper_portfolios.json").read_text()))
    report=json.loads(Path("audits/attribution.json").read_text())
    assert observed["core_gap"]==pytest.approx(report["core_gap"],abs=.01)
    assert sum(observed[k] for k in ["cash_vs_spy","stocks_vs_spy","rebalance_drag"])==pytest.approx(observed["core_gap"])
    result=oil(pd.read_csv("reports/experiments/crisis_diversifier_proxy_prices.csv",parse_dates=["date"]))
    assert result["tail_bp"]==pytest.approx(report["oil_protocol"]["tail_bp"])
    assert result["advance"]==report["oil_protocol"]["advance"]


def test_vintage_cutoffs_and_delay():
    dates=pd.to_datetime(["2014-06-30","2014-07-01","2016-06-30","2016-07-01"])
    p=pd.DataFrame({"date":dates})
    for rules in (EARLY,RULES):
        for rule in rules.values():
            for k,_,_ in rule["terms"]:
                p[k]=1.
    sales=pd.Series([1.]*4)
    for name in RULES:
        v=vintage(p,sales,name,0)
        assert pd.isna(v[0]) and v[1]==path_score(p,sales,EARLY[name])[1]
        assert v[3]==path_score(p,sales,RULES[name])[3]
        delayed=vintage(p,sales,name,90)
        assert pd.isna(delayed[1]) and delayed[3]==path_score(p,sales,EARLY[name])[3]
