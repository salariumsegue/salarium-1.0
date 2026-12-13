from types import SimpleNamespace
import json
import numpy as np
import pandas as pd
from phase3.expand import expand, apply_proxy
from lab.discovery.panel import _asof


def fixture():
    rows = [
        ("revenue", "annual", "2017-01-01", "2017-12-31", "2018-02-01", 100),
        ("assets", "instant", None, "2017-12-31", "2018-01-10", 90),
        ("equity", "instant", None, "2017-12-31", "2018-02-07", 20),
        ("cfo", "ytd9", "2017-01-01", "2017-09-30", "2017-11-01", 12),
        ("cfo", "quarter", "2017-10-01", "2017-12-31", "2018-03-01", 5),
        ("cfo", "annual", "2017-01-01", "2017-12-31", "2018-04-01", 19),
    ]
    for start, end in zip(["01-01", "04-01", "07-01", "10-01"], ["03-31", "06-30", "09-30", "12-31"]):
        rows.append(("capex", "quarter", "2017-"+start, "2017-"+end, "2018-01-31", 3))
    df = pd.DataFrame(rows, columns=["field","kind","start","end","filed","val"]).assign(ticker="AAA")
    for field in ("start","end","filed"):
        df[field] = pd.to_datetime(df[field])
    return SimpleNamespace(facts=df)


def test_period_sums_and_availability():
    inp = fixture()
    stats = expand(inp)
    json.dumps(stats)
    assert stats == dict(added=1, earlier=1, delayed_instants=1, four_quarters=1, nine_plus_one=1)
    keys = pd.DataFrame({"date":pd.to_datetime(["2018-02-01","2018-03-01","2018-03-02"]), "ticker":"AAA"})
    result = _asof(inp.facts[inp.facts.kind=="annual"], keys, 0, 456, "")
    assert pd.isna(result.capex.iloc[0]) and result.capex.iloc[1] == 12
    assert pd.isna(result.cfo.iloc[1]) and result.cfo.iloc[2] == 17


def test_gaps_direct_ties_and_cutoff():
    inp = fixture()
    f = inp.facts
    f.loc[f.field.eq("capex") & f.start.eq("2017-04-01"), "start"] += pd.Timedelta(days=1)
    f.loc[f.field.eq("cfo") & f.kind.eq("annual"), "filed"] = pd.Timestamp("2018-03-01")
    f.loc[f.field.eq("assets"), "filed"] = pd.Timestamp("2020-01-01")
    assert expand(inp)["added"] == 0
    assert "assets" not in set(inp.facts.field)
    assert inp.facts.query('field=="cfo" and kind=="annual"').val.item() == 19


def test_proxy_gated_and_reported_values_preserved():
    inp = fixture()
    expand(inp)
    p = pd.DataFrame(dict(ticker="AAA", date=pd.date_range("2018-02-07", periods=4),
                          assets=[90,90,90,100], equity=20, liabilities=[np.nan, np.nan, 65, np.nan]),
                     index=[4,8,10,15])
    assert apply_proxy(p, inp) == 1
    assert p.proxy_used.tolist() == [False, True, False, False]
    assert p.liabilities.dropna().tolist() == [70, 65]


def test_no_quarters():
    inp = fixture()
    inp.facts = inp.facts[inp.facts.kind=="annual"]
    assert expand(inp)["added"] == 0
