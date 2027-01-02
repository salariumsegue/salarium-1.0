"""Diagnostic checks only. The registered discovery rules stay unchanged."""
import json

import pandas as pd

from lab.discovery import adversary
from scripts.audit_placebo import audit


def test_retrospective(tmp_path):
    # No openings file, market data or post-discovery outcomes are required.
    rows = [dict(id=str(i), name="example", generation=i) for i in range(4)]
    (tmp_path / "registry.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "results").mkdir()
    for i, p in enumerate((0.005, 0.2, None)):
        tests = [dict(name="signal", passed=i == 1),
                 dict(name="multiple_testing", passed=False),
                 dict(name="placebo", passed=i == 0, value=p)]
        (tmp_path / "results" / f"{i}.json").write_text(json.dumps(dict(attacks=tests, t=i)))
    report = audit(tmp_path, through=2)
    assert report["registered"] == report["multiple_testing_failed"] == 3
    assert report["missing_p"] == ["2"]
    assert report["placebo_failed"] == 1 and report["placebo_only_failure"] == 0
    assert [r["id"] for r in report["directional_passes"]] == ["1"]
    assert [r["id"] for r in report["placebo_passes"]] == ["0"]


def test_month_shuffle_distinguishes_timing_from_fixed_ranks(monkeypatch):
    # Both examples have the same perfect monthly Spearman correlation.
    # The first has fixed firm ranks. The second rotates them each month.
    monkeypatch.setattr(adversary, "PLACEBO_DRAWS", 20)
    panel = pd.MultiIndex.from_product(
        [pd.date_range("2012-01-01", periods=24, freq="MS"), range(60)],
        names=["date", "ticker"]).to_frame(index=False)
    for step, expected in [(0, 1.0), (1, 1 / 21)]:
        s = (panel.ticker + step * (panel.index // 60)) % 60
        panel["fwd"] = s / 1000
        observed = adversary.ic_series(s, panel).mean()
        assert observed > 0.999
        assert adversary.placebo_p(s, panel, observed, 42) == expected


def test_draw_accounting_does_not_change_test(monkeypatch):
    monkeypatch.setattr(adversary, "PLACEBO_DRAWS", 4)
    for kind in ("fixed", "rotating", "sparse", "constant"):
        n = 49 if kind == "sparse" else 52
        panel = pd.MultiIndex.from_product(
            [pd.date_range("2016-01-01", periods=24, freq="MS"), range(n)],
            names=["date", "ticker"]).to_frame(index=False)
        values = panel.ticker if kind != "constant" else panel.ticker * 0
        if kind == "rotating":
            values = (values + panel.index // n) % n
        panel["fwd"] = panel.ticker / n
        stats = {}
        plain = adversary.placebo_p(values, panel, 0.9, 77)
        assert adversary.placebo_p(values, panel, 0.9, 77, diagnostics=stats) == plain
        assert len(stats["draws"]) == 4
        assert stats["draws"][0]["median_overlap"] == n
        assert stats["empty_draws"] == (4 if kind == "sparse" else 0)
        assert stats["undefined_draws"] == (4 if kind == "constant" else 0)
        assert stats["review"] == (kind in ("constant", "sparse"))
        if kind == "fixed":
            assert stats["pairs"] == 23 and stats["rank_persistence"] > .9999
        if kind == "rotating":
            assert stats["rank_persistence"] < .99
        json.dumps(stats, allow_nan=False)
