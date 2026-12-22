from copy import deepcopy
import json
from pathlib import Path

import pandas as pd
import pytest

from audits.core_selection import compare
from audits.recovery_canary import simulate
from lab.discovery import run
from scripts.check_ai_paper_close import check, PUBLIC


def test_readiness_has_no_candidate_outcomes(monkeypatch):
    panel = pd.DataFrame({"date": pd.to_datetime(["2019-01-31"] * 2),
                          "member_count": [4, 4], "fwd": [99, 99]})

    def score(window, spec, history):
        assert "fwd" not in window
        return pd.Series(spec, index=window.index)

    monkeypatch.setattr(run, "score", score)
    a = {"id": "a", "spec": [1., None]}
    b = {"id": "b", "spec": [1., 2.]}
    assert run.data_ready([a, b], panel, {}) == ([b], {"a": .25})


def test_rank_diagnostic_matches_sectors():
    panel = pd.DataFrame({
        "signal_date": ["2026-12-10"] * 3, "entry_date": ["2026-12-11"] * 3,
        "exit_date": ["2026-12-18"] * 3, "ticker": ["A", "B", "C"],
        "sector": ["one", "one", "two"], "core_score": [3, 2, 1],
        "momentum": [1, 2, 3], "total_return": [.1, .2, -.1], "cash_return": [0.] * 3})
    out = compare(panel, n=1)["ending_nav"]
    assert out["sector_matched_momentum"] > out["core"] > out["momentum"]
    panel.loc[1, "total_return"] = None
    with pytest.raises(ValueError):
        compare(panel, n=1)


def test_canary_never_accepts_holdout():
    prices = pd.DataFrame({"SPY": [1.], "BIL": [1.]}, index=pd.to_datetime(["2020-01-02"]))
    with pytest.raises(ValueError):
        simulate(prices, True)


def test_ai_paper_close_is_append_only():
    book = json.loads(Path(PUBLIC).read_text())
    check(book, book, book["signal_date"])
    with pytest.raises(ValueError):
        check(book, book, "2028-01-01")
    changed = deepcopy(book)
    changed["portfolio"]["observations"][0]["nav"] += 1
    with pytest.raises(ValueError):
        check(book, changed, book["signal_date"])
