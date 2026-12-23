from types import SimpleNamespace

import numpy as np
import pandas as pd

from lab.discovery.frontier import IDEAS, trailing_mechanisms
from lab.discovery.generator import propose


def test_trailing_mechanisms_use_only_signal_close_and_earlier():
    dates = pd.bdate_range("2014-01-01", periods=160)
    returns = np.random.default_rng(3).normal(0, 0.012, size=(160, 3))
    price = pd.DataFrame(100 * (1 + returns).cumprod(axis=0), index=dates, columns=["SPY","A","B"])
    volume = price * 10000
    inp = SimpleNamespace(prices=price, closes=price, volume=volume)
    p = pd.DataFrame(dict(date=[dates[140]] * 2, ticker=["B", "A"]), index=[11, 3])
    actual = trailing_mechanisms(p, inp)
    assert actual.notna().all().all()
    assert np.isclose(actual.at[11, "lottery_avoidance"], -returns[120:141, 2].max())
    price.iloc[141:] = np.nan
    volume.iloc[141:] = 0
    pd.testing.assert_frame_equal(trailing_mechanisms(p, inp), actual)
    volume.loc[:, "A"] = 0
    price.loc[:, "B"] = np.nan
    sparse = trailing_mechanisms(p, inp)
    assert sparse.loc[11].isna().all()
    assert sparse.loc[3, ["liquidity_recovery", "volume_pressure"]].isna().all()


def test_proposals_and_full_membership_gate_without_outcomes():
    from lab.discovery.run import data_ready
    past = propose([], {}, 5, 10, set(IDEAS))
    ideas = propose(past, {}, 6, 10, set(IDEAS))
    assert len(ideas) == 10
    assert all(h["trigger"] == "generation_6" for h in ideas)
    panel = pd.DataFrame(dict(date=np.repeat(range(12), 50), member_count=100))
    for h in ideas:
        panel[h["spec"]["metric"]] = np.tile(np.arange(50.), 12)
    panel.loc[0, "liquidity_recovery"] = np.nan
    ready, deferred = data_ready(ideas, panel, {})
    assert len(ready) == 9 and len(deferred) == 1
    assert all(h["spec"]["metric"] != "liquidity_recovery" for h in ready)
