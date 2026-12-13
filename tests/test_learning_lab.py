import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from lab.learning import FEATURES, cross_section, design, maturity, predict, select, train
from lab.agents import search
from lab.ledger import account, resolve
from lab.close import mark


def fixture():
    rng = np.random.default_rng(88)
    prices = pd.DataFrame(np.exp(rng.normal(0,.01,(300,52))).cumprod(axis=0),
                          index=pd.bdate_range("2024-01-02",periods=300),
                          columns=["SPY","BIL"]+[str(i) for i in range(50)])
    frame = cross_section(prices.iloc[:260])
    return prices, frame


def test_delayed_labels_and_orthogonality():
    p, f = fixture()
    z,x = design(f)
    assert np.max(abs(z.T@x)) < 1e-9
    rec = dict(features=f.to_dict("index"), as_of=str(p.index[259].date()),
               scores=f[["rsi14"]].to_dict("index"))
    assert resolve(rec,p.iloc[:280]) is None
    result = resolve(rec,p.iloc[:281])
    assert result["end"] == str(p.index[280].date())
    assert result["entry"] == str(p.index[260].date())
    assert np.isclose(result["labels"]["1"],p.iloc[280]["1"]/p.iloc[260]["1"]-1)
    with pytest.raises(ValueError):
        maturity(f,p.iloc[280].iloc[:10])


def test_no_leakage_and_recursion():
    p, f = fixture()
    seed = json.loads(Path("lab/seed.json").read_text())
    date = "2026-06-01"
    base = predict(f,seed,date)[0]
    future = seed+[(date, np.full((len(FEATURES),len(FEATURES)+1),10000))]
    pd.testing.assert_frame_equal(base,predict(f,future,date)[0])
    assert not np.allclose(train(seed,date,"online"),train(seed,date,"rolling"))
    a = search(seed)
    b = search(seed,a)
    assert b["trials"][:4] == a["trials"]
    assert len({tuple(t["mask"]) for t in b["trials"]}) == 8
    assert b["trials"][-1]["parent"] != "seed"


def test_shadow_execution_and_missing_prices():
    p,f = fixture()
    order = select(f.rsi14)
    first = account(None,None,p.iloc[:260],str(p.index[259].date()))
    second = account(first,order,p.iloc[:261],str(p.index[260].date()))
    assert np.isclose(second["nav"],100000/1.001)
    assert len(second["positions"]) == 20
    late = account(first,order,p.iloc[:262],str(p.index[261].date()))
    assert not late["positions"]
    with pytest.raises(ValueError):
        mark({"bad":1.},{"bad":np.nan})


def test_continuous_release():
    data = json.loads(Path("web/public/data/continuous.json").read_text())
    points = data["points"]
    assert len(points)==138 and points[-1]["date"]=="2026-06-18"
    assert all(a["date"] < b["date"] for a,b in zip(points,points[1:]))
    assert np.isclose((points[-1]["value"]/100000)**(25.2/137)-1,data["core"]["annualized_net_return"])


def test_execution_requires_actual_quotes():
    from lab.close import executable
    target = {"BIL": .25, "A": .5, "B": .25}
    quotes = {"BIL": 91., "A": 34., "B": np.inf}
    assert executable(target, quotes, {"BIL": 1.}) == {"A": .5, "BIL": .5}
    assert target["BIL"] == .25
    with pytest.raises(ValueError):
        executable(target, quotes, {"B": 1.})
    with pytest.raises(ValueError):
        executable(target, {"A": 40.}, {})
