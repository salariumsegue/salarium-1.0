from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from lab.discovery.adaptive import predict, with_state, state_report, support
from lab.discovery.agents import generate, priority
from lab.discovery.run import data_ready
from lab.discovery.signals import score, spec_id


def sample(n=65):
    dates = pd.date_range("2012-01-31", "2019-10-31", freq="ME")
    rng = np.random.default_rng(19)
    df = pd.DataFrame({"date": np.repeat(dates, n),
                       "ticker": np.tile([str(i) for i in range(n)], len(dates)),
                       "member_count": n})
    df["exit_date"] = df.date + pd.Timedelta(days=31)
    df["stress"] = (df.date.dt.month > 6).astype(float)
    for col in ("cfo assets prev_assets net_income prev_net_income revenue prev_revenue cash "
                "liabilities current_assets current_liabilities operating_income market_cap equity "
                "volume_pressure liquidity_recovery lottery_avoidance stress_resilience "
                "asset_light_growth liquid_buffer industry_cash_yield debt_service_buffer").split():
        df[col] = rng.lognormal(size=len(df))
    df["fwd"] = rng.normal(size=len(df))
    return df


def test_budget_diversity_and_proposal_blindness():
    p = sample()
    with patch("lab.discovery.adaptive.learner", side_effect=AssertionError("proposal cannot fit")):
        ideas, stats = generate([], {}, 7, 10, p)
        other, _ = generate([], {}, 7, 10, p.assign(fwd=-p.fwd))
        assert ideas == other
        assert 5 <= len(ideas) <= 10 and len(stats["allocated"]) >= 5
        assert {h["spec"].get("model") for h in ideas} >= {"forest","boost"}
        assert all(h["id"] == spec_id(h["spec"]) for h in ideas)
        assert data_ready(ideas, p, {}) == (ideas, {})
        prior = {h["id"]:dict(failed=["factor_controls","costs_25bps"], t=3.) for h in ideas}
        later, summary = generate(ideas, prior, 8, 6, p)
        assert later and len(later) <= 6 and summary["completed"] == len(ideas)
        assert set(prior).isdisjoint(h["id"] for h in later)
        insufficient, _ = generate([], {}, 7, 10, p.assign(member_count=200))
        assert not insufficient
        with pytest.raises(ValueError):
            generate(ideas, {}, 8, 10, p)


def test_prior_failure_changes_competition():
    stats = {"tested": 1, "factor_pass": 0, "cost_pass": 0, "failures": {"costs_50bps":1}}
    m = {"metrics": {"a":stats}}
    assert priority(m,"a") < priority(m,"untested")
    stats.update(cost_pass=1, factor_pass=1, failures={})
    assert priority(m,"a") > priority(m,"untested")


@pytest.mark.parametrize("model", ["boost", "forest"])
def test_fit_is_purged_and_predictions_are_frozen(model):
    p = sample()
    spec = dict(kind="ml", model=model, parts=[["volume_pressure",1],["cash_profitability",1]])
    early = p[p.date.dt.year <= 2014].copy()
    a = predict(early, spec)
    assert a[early.date.dt.year < 2014].isna().all()
    assert a.notna().sum() == 12 * 65
    early.loc[early.exit_date >= "2014-01-01", "fwd"] *= -1
    pd.testing.assert_series_equal(a, predict(early, spec))
    pd.testing.assert_series_equal(support(early.drop(columns="fwd"),spec).notna(), a.notna())
    late = p[p.date.dt.year == 2019].copy()
    late["date"] += pd.DateOffset(years=2)
    late["exit_date"] += pd.DateOffset(years=2)
    frozen = predict(late.drop(columns="fwd"), spec, development=p)
    assert frozen.notna().all()
    mixed = pd.concat([p, late.assign(fwd=999)], ignore_index=True)
    pd.testing.assert_series_equal(frozen, predict(late, spec, development=mixed))


def test_regime_is_as_of_and_changes_rank_not_just_scale():
    spy = pd.Series(np.random.default_rng(1).lognormal(size=400), index=pd.bdate_range("2011-01-01", periods=400))
    days = pd.DataFrame({"date": spy.index[:350]})
    before = with_state(days,spy)
    spy.iloc[350:] = 0.
    pd.testing.assert_frame_equal(before,with_state(days,spy))
    assert before.stress.iloc[:273].isna().all()
    p = sample()
    stats = state_report(pd.Series(.1, index=p.date.unique()), p)
    assert sum(row["months"] for row in stats.values()) == p.date.nunique()
    spec = dict(kind="mechanism",operator="rotation",parts=[["cash_to_assets",1],["volume_pressure",1]])
    assert not score(p.assign(stress=1.),spec).equals(score(p.assign(stress=0.),spec))


def test_registered_learner_runs_all_attacks_without_using_sealed_returns(monkeypatch):
    from lab.discovery import adversary
    monkeypatch.setattr(adversary, "PLACEBO_DRAWS", 2)
    p = sample()
    rng = np.random.default_rng(17)
    for key in ("mom12_1","rev1m","vol60","beta"):
        p[key] = rng.normal(size=len(p))
    spec = dict(kind="ml", model="boost",
                parts=[["volume_pressure",1],["cash_profitability",1],["cash_to_assets",1]])
    config = dict(discovery=["2012-01-01","2019-12-31"],lag_days=90,reused_tickers=["1"])
    res = adversary.attack(spec, dict(pit=p, lag=p, survivor=p), config, 63)
    assert res["months"] > 50
    assert len(res["attacks"]) == 11
    assert res["controlled_by_state"]["high_volatility"]["months"] > 12
    assert res["controlled_by_state"]["low_volatility"]["months"] > 12
    assert "multiple_testing" in res["failed"]


def test_counterexample_is_triggered_by_real_failures_only():
    from lab.discovery.adaptive import unexplained
    from lab.discovery.agents import counterexample
    from lab.discovery.signals import with_controls
    panel = with_controls(sample())
    for key in ("mom12_1","rev1m","vol60","beta"):
        panel[key] = np.random.default_rng(len(key)).normal(size=len(panel))
    row = dict(metrics=["volume_pressure"], t=1.68, coverage=.78, factor_t_loss=1.63,
               failed=["factor_controls"])
    memory = {"trials":{"a":row}}
    assert counterexample(memory, {"volume_pressure"}) == (1.63, "a", "volume_pressure")
    row["failed"].append("ticker_mapping")
    assert not counterexample(memory, {"volume_pressure"})
    subset = panel.iloc[:65]
    ranks = subset.rev1m.rank(pct=True)
    a = ranks + .005 * (ranks - ranks.mean()).abs()
    residual = unexplained(a, subset)
    assert len(residual.dropna()) == 65
    assert abs(residual.corr(subset.rev1m.rank())) < .25
