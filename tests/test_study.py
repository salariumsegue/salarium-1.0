from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pytest

from lab import study as lab


def test_lagged_feedback_and_limits():
    row = dict(as_of="2026-12-11", end="2027-01-13", recorded="2027-01-14",
               loss={k:float(k!="quality") for k in lab.EXPERTS})
    assert lab.allocation([row], "2027-01-14") == (dict.fromkeys(lab.EXPERTS,.25),0)
    w,n = lab.allocation([row], "2027-01-15")
    assert n==1 and .25 < w["quality"] <= .625 and min(w.values()) >= .125
    assert sum(w.values()) == pytest.approx(1)


def test_controls_remove_pure_momentum():
    rng = np.random.default_rng(32)
    controls = pd.DataFrame(rng.normal(size=(200,4)), columns=lab.CONTROLS)
    with pytest.raises(ValueError, match="Degenerate"):
        lab.standardized(controls[["trend"]], controls)
    result = lab.standardized(pd.DataFrame(rng.normal(size=(200,2))),controls)
    assert abs(controls.rank(pct=True).T @ result).max().max() < 1e-9


def test_prospective_cycle(tmp_path, monkeypatch):
    rng = np.random.default_rng(22)
    dates = pd.bdate_range("2027-01-04", periods=23)
    names = [f"S{i}" for i in range(175)]
    prices = pd.DataFrame(np.exp(rng.normal(0,.01,(23,175))).cumprod(axis=0),
                          index=dates, columns=names)
    for k,s in [("SOURCE","source"),("ROOT","experiment"),("PUBLIC","summary.json")]:
        monkeypatch.setattr(lab,k,tmp_path/s)
    def values():
        return dict(zip(names, rng.standard_normal(len(names)).tolist()))
    monkeypatch.setattr(lab, "quality",lambda *_:dict(scores=values(), status="fixture",
        evidence={t:{"filed":"2026-11-30"} for t in names}))
    def run(i):
        d = str(dates[i].date())
        file = lab.SOURCE/f"{d}.json"
        if not file.exists():
            lab.save(file, dict(model="frozen",as_of=d,
                 scores=pd.DataFrame({k:values() for k in ["core", *lab.EXPERTS[:3]]}).to_dict("index"),
                 features=pd.DataFrame({k:values() for k in lab.CONTROLS}).to_dict("index")))
        lab.study(prices.iloc[:i+1], dates[i].to_pydatetime().replace(hour=20,tzinfo=ZoneInfo("America/New_York")))
        return lab.load(lab.PUBLIC)
    first = run(0)
    assert first["test"] and first==run(0)
    assert not run(19)["test"]
    second = run(20)
    assert second["test"] and second["settled"] == 0
    day = run(21)
    assert day["settled"]==day["validation"]["n"]==1 and day["window"]==0
    assert day["validation"]["results"] == {} and not day["promotion_allowed"]
    assert run(22)["window"]==1
    path=next((lab.ROOT/"outcomes").glob("*.json"))
    path.write_text(path.read_text()+" ")
    with pytest.raises(ValueError, match="outcome changed"):
        run(22)


def test_preopen_cutoff_and_label_coverage():
    p = pd.DataFrame({"A":np.ones(22)},index=pd.bdate_range("2027-01-04",periods=22))
    pred = dict(as_of="2027-01-04",recorded_at="2027-01-05T09:00:00-05:00",panel={"A":{"core":1}})
    with pytest.raises(ValueError,match="before entry"):
        lab.settle(pred,p)
    with pytest.raises(ValueError,match="95%"):
        lab.measure(pred,{}, {})
