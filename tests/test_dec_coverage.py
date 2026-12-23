import pandas as pd
from lab.discovery.panel import Inputs, restore_discovery_history, _asof


def sample():
    dates = pd.to_datetime(["2018-12-31", "2019-02-01", "2019-02-04", "2020-01-02"])
    p = pd.DataFrame({"META": [12., 13., 15., 20.]}, index=dates)
    m = pd.DataFrame([["FB", "2013-12-23", "2022-06-09"], ["META", "2022-06-09", ""]],
                     columns=["ticker", "start", "end"])
    cik = pd.DataFrame({"ticker": ["FB", "META"], "cik": ["", "1326801"]})
    facts = pd.DataFrame(dict(ticker="META", field="rnd", kind="annual",
                              end=pd.to_datetime(["2018-12-31", "2019-12-31"]),
                              filed=pd.to_datetime(["2019-02-01", "2020-01-02"]), val=[0., 8.]))
    return Inputs(p, p.copy(), p.copy(), p * 0 + 1, facts, m, cik)


def test_discovery_alias_recovers_reported_zero_only_when_public():
    inp = sample()
    assert restore_discovery_history(inp)["symbols"] == ["FB"]
    assert inp.prices.FB.iloc[:3].tolist() == [12., 13., 15.]
    assert pd.isna(inp.prices.FB.iloc[-1])
    assert inp.facts.query("ticker == 'FB'").val.tolist() == [0.]
    keys = pd.DataFrame(dict(ticker="FB", date=inp.prices.index[1:3]))
    out = _asof(inp.facts, keys, 0, 456, "")
    assert pd.isna(out.rnd.iloc[0]) and out.rnd.iloc[1] == 0.
    assert _asof(inp.facts, keys, 90, 456, "").rnd.isna().all()
    assert restore_discovery_history(inp)["recovered"] == 0


def test_discovery_alias_preserves_other_issuer_and_existing_quotes():
    inp = sample()
    inp.cik.loc[0, "cik"] = "999"
    assert restore_discovery_history(inp)["recovered"] == 0
    assert "FB" not in inp.prices
    inp = sample()
    inp.prices["FB"] = [float("nan")] * 3 + [49.]
    restore_discovery_history(inp)
    assert inp.prices.FB.iloc[-1] == 49.
    assert inp.cik.cik.iloc[0] == ""
