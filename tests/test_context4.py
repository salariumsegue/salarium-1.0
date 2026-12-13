import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from phase3.context4 import _speed, _stress, _summarize, investigate


def test_filing_cutoff_staleness_and_late_comparison():
    x = pd.DataFrame({"ticker": ["A"]*3, "kind": "annual", "field": "revenue",
                      "end": pd.to_datetime(["2015-12-31", "2014-12-31", "2015-12-31"]),
                      "filed": pd.to_datetime(["2016-02-01", "2016-03-30", "2016-04-05"])})
    keys = pd.DataFrame({"ticker": "A", "date": pd.to_datetime(
        ["2016-05-01", "2016-02-01", "2016-02-02", "2017-04-02"])}, index=[1, 8, 4, 3])
    result = _speed(x, keys)
    assert result.loc[[1, 4]].tolist() == [-32, -32]
    assert result.loc[[8, 3]].isna().all()


def test_regime_excludes_signal_close_and_unwarmed_windows():
    p = pd.Series(np.arange(350)+100., index=pd.bdate_range("2016-01-01", periods=350))
    s = _stress(p)
    assert s.iloc[:274].isna().all()
    p.iloc[-2] *= 10
    assert _stress(p).iloc[:-1].equals(s.iloc[:-1])
    assert _stress(p).iloc[-1] and not s.iloc[-1]
    assert _summarize([(True, 1.)]*11 + [(False, .5)]*12)["high_minus_normal"] is None
    assert _summarize([(True, 1.)]*12 + [(False, .5)]*12)["high_minus_normal"] == .5


def test_context_no_partial_month_or_holdout():
    rng = np.random.default_rng(81)
    idx = pd.bdate_range("2016-01-01", periods=350)
    inp = SimpleNamespace(prices=pd.DataFrame({"SPY": np.arange(350)+100.}, index=idx),
                          facts=pd.DataFrame(columns=["ticker", "field", "kind", "filed", "end"]))
    p = pd.DataFrame(rng.normal(size=(60, 5)), columns=["mom12_1","rev1m","vol60","beta","fwd"])
    p = p.assign(date=idx[300], exit_date=idx[322], ticker=p.index.astype(str),
                 cash_return=p.fwd, sector="a")
    out = investigate(inp, p)
    json.dumps(out, allow_nan=False)
    assert out["signals"]["cash_return"]["normal"]["mean_ic"] == pytest.approx(1)
    p.loc[0, "fwd"] = np.nan
    stats = investigate(inp, p)["signals"]["cash_return"]
    assert stats["months_missing_exit"] == 1 and stats["normal"]["mean_ic"] is None
    p.loc[0, "exit_date"] = pd.Timestamp("2020-01-02")
    with pytest.raises(ValueError):
        investigate(inp, p)
