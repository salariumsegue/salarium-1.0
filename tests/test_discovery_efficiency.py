"""The adaptive screen sees input coverage and historical decisions only."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd

from lab.discovery.agents import generate, historical_match
from lab.discovery.altdata import filing_quarters, insider_features
from lab.discovery.memory import build_memory
from lab.discovery.run import inputs_status
from lab.discovery.signals import score


def panel():
    days = pd.date_range("2012-01-31", periods=30, freq="ME")
    raw = np.tile(np.arange(1., 61.), len(days))
    return pd.DataFrame(dict(date=np.repeat(days, 60), member_count=60,
                             assets=1., cfo=raw, buyers=raw, sellers=0.))


def test_rejects_relabelled_historical_rank_without_labels():
    p = panel()
    before = [{"id":"past", "generation":4,
               "spec":dict(kind="single", metric="cash_profitability", sign=-1)}]
    with patch("lab.discovery.agents.score", wraps=score) as scorer:
        candidates, audit = generate(before, {"past":{"t":0}}, 7, 10, p.assign(fwd=1.))
        assert "fwd" not in scorer.call_args.args[0]
    assert not candidates
    assert audit["matches"][0]["previous"] == "past"
    assert audit["matches"][0]["correlation"] == -1.
    assert audit["rejected"]["historical_redundancy"] == 1
    sparse = p.cfo.where(p.cfo < 50)
    assert historical_match(p.buyers, {"old": sparse}, p.date) is None


def test_alternative_data_can_compete_and_no_quota_must_be_filled():
    p = panel()
    rng = np.random.default_rng(100)
    p["filing_similarity"] = rng.random(len(p))
    p["prev_assets"] = 1.
    p["revenue"] = rng.random(len(p))
    p["prev_revenue"] = 1.
    candidates, audit = generate([], {}, 7, 10, p)
    assert {"Insider conviction", "Annual reporting"} <= {h["role"] for h in candidates}
    assert len(candidates) == audit["selected"] < audit["budget"]
    assert candidates == generate([], {}, 7, 10, p.assign(fwd=-p.cfo))[0]


def test_counts_each_source_once_and_issuer_aliases_once(tmp_path):
    registry = [{"id":"x", "generation":4, "spec":dict(kind="mechanism", operator="joint",
                 parts=[["insider_breadth", 1], ["insider_net", 1]])}]
    usage = build_memory(registry, {"x":dict(t=.2)})["sources"]
    assert usage["insider"]["tested"] == usage["prices"]["tested"] == 1
    assert usage["insider"]["last_generation"] == 4
    assert usage["filing_language"]["tested"] == 0
    inp = SimpleNamespace(cik=pd.DataFrame(dict(ticker=["A", "B"], cik=["00001","1"])),
                          facts=pd.DataFrame(dict(ticker=["A","B"], field="cfo",
                                                  filed=pd.Timestamp("2019-03-01"))))
    status = inputs_status(tmp_path, inp)
    assert status["cash_flow_companies"] == 1 and status["cash_flow_tickers"] == 2


def test_missing_archive_and_unknown_trade_values_stay_missing(tmp_path):
    assert not filing_quarters(tmp_path)
    manifest = {"first":"2018q1","last":"2019q1","missing":["2018q3","2019q2"],"quarters":4}
    (tmp_path / "manifest_insider.json").write_text(json.dumps(manifest))
    quarters = filing_quarters(tmp_path)
    trades = pd.DataFrame(dict(ticker=["A","B"], filed=pd.to_datetime(["2018-01-01","2019-03-31"]),
                               value=[5.,np.nan], owner=["x",None], code=["P","P"]))
    keys = pd.DataFrame(dict(ticker=["A","A","A","B"],
                             date=pd.to_datetime(["2018-10-01","2019-04-01","2019-04-02","2019-04-01"])))
    out = insider_features(trades, keys, 0, quarters)
    assert out.loc[[0,2]].isna().all().all()
    assert out.loc[1].eq(0).all()
    assert pd.isna(out.loc[3,"buy_value"]) and pd.isna(out.loc[3,"buyers"])
    assert insider_features(trades, keys, 1, quarters).loc[2].eq(0).all()
