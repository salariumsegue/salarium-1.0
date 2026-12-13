import json

import numpy as np
import pandas as pd
import pytest

from lab.discovery import adversary, generator, panel as P, run
from lab.discovery.signals import METRICS, ic_series, nw_t, score, spec_id, with_controls
from lab.sec_agent import PROJECT_CONTACT, user_agent


def fact(ticker, field, kind, start, end, filed, val):
    return dict(ticker=ticker, field=field, kind=kind, start=pd.Timestamp(start) if start else pd.NaT,
                end=pd.Timestamp(end), filed=pd.Timestamp(filed), val=float(val))


def keys(*pairs):
    return pd.DataFrame([dict(ticker=t, date=pd.Timestamp(d)) for t, d in pairs])


def test_sec_agent_requires_contact_email():
    assert user_agent("Salarium Research/2.0 (+https://github.com/x/y/issues)") == PROJECT_CONTACT
    assert user_agent("Acme Research ops@acme.example") == "Acme Research ops@acme.example"
    assert "@" in PROJECT_CONTACT


def test_filing_is_public_only_from_the_next_day_and_first_report_wins():
    t = pd.DataFrame([
        fact("X", "net_income", "annual", "2019-01-01", "2019-12-31", "2020-02-10", 10),
        fact("X", "net_income", "annual", "2018-01-01", "2018-12-31", "2019-02-11", 8),
        # The 2020 10-K restates 2019 in its comparatives; the first report must win.
        fact("X", "net_income", "annual", "2020-01-01", "2020-12-31", "2021-02-09", 12),
    ])
    first = t.sort_values("filed").drop_duplicates(["ticker", "field", "kind", "end"])
    k = keys(("X", "2020-02-10"), ("X", "2020-02-11"), ("X", "2021-03-01"))
    out = P._asof(first, k, 0, P.MAX_AGE_DAYS, "")
    assert out.net_income.tolist()[0] == 8          # 2019 report not yet public on its filing day
    assert out.net_income.tolist()[1] == 10
    assert out.prev_net_income.tolist()[1] == 8
    assert out.net_income.tolist()[2] == 12 and out.prev_net_income.tolist()[2] == 10


def test_late_filing_for_old_period_cannot_displace_newer_period_and_lag_delays():
    t = pd.DataFrame([
        fact("X", "assets", "instant", None, "2021-12-31", "2022-02-01", 100),
        fact("X", "assets", "instant", None, "2020-12-31", "2022-03-01", 90),
    ])
    k = keys(("X", "2022-03-15"))
    assert P._asof(t, k, 0, P.MAX_AGE_DAYS, "").assets.iloc[0] == 100
    assert P._asof(t, k, 60, P.MAX_AGE_DAYS, "").assets.isna().iloc[0]
    stale = keys(("X", "2023-06-30"))
    assert P._asof(t, stale, 0, P.MAX_AGE_DAYS, "").assets.isna().iloc[0]


def test_fourth_quarter_is_derived_from_annual_minus_nine_months():
    f = pd.DataFrame([
        fact("X", "net_income", "annual", "2020-01-01", "2020-12-31", "2021-02-10", 100),
        fact("X", "net_income", "ytd9", "2020-01-01", "2020-09-30", "2020-11-01", 70),
    ])
    out = P.derive_fourth_quarters(f)
    q = out[out.kind == "quarter"].iloc[0]
    assert q.val == 30 and q.end == pd.Timestamp("2020-12-31") and q.filed == pd.Timestamp("2021-02-10")
    assert "ytd9" not in set(out.kind)


def test_membership_is_point_in_time():
    m = pd.DataFrame(dict(ticker=["A", "B", "C"], start=["2010-01-04", "2010-01-04", "2015-06-01"],
                          end=["", "2014-03-03", ""]))
    assert P.members_on(m, pd.Timestamp("2013-01-31")) == {"A", "B"}
    assert P.members_on(m, pd.Timestamp("2014-03-03")) == {"A"}
    assert P.members_on(m, pd.Timestamp("2016-01-29")) == {"A", "C"}


def test_normalize_keeps_first_filing_and_maps_tickers():
    raw = pd.DataFrame([
        dict(cik=1, taxonomy="us-gaap", tag="NetIncomeLoss", unit="USD", start="2019-01-01", end="2019-12-31",
             val=5, filed="2020-02-01", form="10-K", fp="FY", fy="2019", accn="a"),
        dict(cik=1, taxonomy="us-gaap", tag="NetIncomeLoss", unit="USD", start="2019-01-01", end="2019-12-31",
             val=6, filed="2021-02-01", form="10-K", fp="FY", fy="2020", accn="b"),
        dict(cik=1, taxonomy="us-gaap", tag="NetCashProvidedByUsedInOperatingActivities", unit="USD",
             start="2019-01-01", end="2019-12-31", val=9, filed="2020-02-01", form="10-K", fp="FY", fy="2019",
             accn="a"),
    ])
    out = P.normalize_facts(raw, pd.DataFrame(dict(ticker=["X"], cik=["1"])))
    ni = out[out.field == "net_income"]
    assert len(ni) == 1 and ni.val.iloc[0] == 5
    assert out[out.field == "cfo"].val.iloc[0] == 9


def synthetic(n_names=120, months=120, planted=0.0, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2012-01-31", periods=months, freq="ME")
    rows = []
    for d in dates:
        x = rng.normal(size=n_names)
        r = planted * x * 0.05 + rng.normal(scale=0.05, size=n_names)
        for i in range(n_names):
            rows.append(dict(date=d, ticker=f"T{i}", fwd=r[i], assets=100.0, prev_assets=100.0,
                             net_income=10 + x[i], prev_net_income=10.0, cfo=10.0, market_cap=1e3 * (1 + i),
                             mom12_1=rng.normal(), rev1m=rng.normal(), vol60=rng.random(), beta=rng.random()))
    return with_controls(pd.DataFrame(rows))


def test_adversary_rejects_noise_and_detects_a_planted_signal():
    proto = dict(discovery=["2012-01-01", "2019-12-31"], holdout=["2020-01-01", "2030-01-01"], lag_days=90)
    spec = dict(kind="single", metric="roa", sign=1)
    noise = adversary.attack(spec, {"pit": synthetic(planted=0)}, proto, trials=50)
    assert not noise["survived"] and "signal" in noise["failed"]
    strong = synthetic(planted=1.0, seed=1)
    real = adversary.attack(spec, {"pit": strong, "lag": strong, "survivor": strong}, proto, trials=50)
    assert real["t"] > 5 and "signal" not in real["failed"] and "placebo" not in real["failed"]
    assert adversary.holdout(spec, {"pit": strong}, proto)["passed"]


def test_bonferroni_bar_rises_with_trials_and_has_floor():
    assert adversary.bonferroni_critical(1) == 3.0
    assert adversary.bonferroni_critical(1000) > adversary.bonferroni_critical(100) > 3.0


def test_generator_starts_with_named_strategies_and_never_repeats():
    first = generator.propose([], {}, 0, 10)
    assert [h["name"] for h in first][:5] == [n for n, _, _ in generator.NAMED]
    again = generator.propose(first, {}, 0, 10)
    assert again == []
    results = {h["id"]: dict(t=2.5, failed=["factor_controls", "multiple_testing"]) for h in first}
    nxt = generator.propose(first, results, 1, 10)
    assert nxt and all(h["id"] not in {f["id"] for f in first} for h in nxt)
    assert any(h["trigger"] == "factor_controls" and h["spec"].get("neutralize") for h in nxt)


def test_generator_ignores_holdout_and_structural_failures():
    first = generator.propose([], {}, 0, 10)
    results = {h["id"]: dict(t=4.0, failed=["filing_delay"]) for h in first}
    nxt = generator.propose(first, results, 1, 10)
    assert all(h["role"] == "Fundamental Analyst" for h in nxt)


def test_ledger_is_append_only(tmp_path):
    led = run.Ledger(tmp_path)
    hyp = generator.propose([], {}, 0, 2)
    led.register(hyp)
    led.save_result(hyp[0]["id"], dict(t=1))
    with pytest.raises(ValueError):
        led.save_result(hyp[0]["id"], dict(t=9))
    lines = (tmp_path / "registry.jsonl").read_text().splitlines()
    tampered = json.loads(lines[0])
    tampered["rationale"] = "edited"
    (tmp_path / "registry.jsonl").write_text("\n".join([json.dumps(tampered)] + lines[1:]) + "\n")
    with pytest.raises(ValueError):
        run.Ledger(tmp_path)


def test_timing_uses_only_settled_information():
    p = synthetic(months=30)
    dates = sorted(p.date.unique())
    hist = pd.Series(0.1, index=dates)
    spec = dict(kind="timing", lookback=4, pool=[["roa", 1]])
    s = score(p, spec, {"roa:1": hist.iloc[:1]})
    # With one settled month the lookback minimum is not met anywhere: no signal.
    assert s.isna().all()
    s2 = score(p, spec, {"roa:1": hist})
    first_live = p.date[s2.notna()].min()
    assert first_live >= dates[3]


def test_every_metric_has_a_prior_and_description():
    for m in METRICS.values():
        assert m.prior in (1, -1) and m.describe
    assert spec_id(dict(kind="single", metric="roa", sign=1)) == spec_id({"sign": 1, "metric": "roa", "kind": "single"})


def test_newey_west_t_is_finite_for_constant_noise():
    assert np.isfinite(nw_t(pd.Series(np.random.default_rng(0).normal(size=60))))
    assert np.isnan(nw_t(pd.Series([0.1] * 5)))


def test_registered_study_code_is_untouched_and_workflow_agent_has_contact():
    from pathlib import Path
    from lab import study
    # The v2 study lock covers lab/fundamentals.py; Phase 2 must not alter it.
    assert "SEC_USER_AGENT" in Path("lab/fundamentals.py").read_text()
    flow = Path(".github/workflows/research-close.yml").read_text()
    assert "secrets.SEC_USER_AGENT || 'Salarium-1.0 research project ngillen@iu.edu'" in flow
    assert callable(study.lock)


def test_alt_features_are_point_in_time_and_zero_only_when_covered():
    from lab.discovery.altdata import insider_features, text_features
    trades = pd.DataFrame(dict(ticker=["X", "X", "X"], code=["P", "S", "P"], owner=["a", "b", "c"],
                               value=[100.0, 40.0, 7.0],
                               filed=pd.to_datetime(["2020-01-10", "2020-02-01", "2020-03-31"])))
    k = keys(("X", "2020-03-31"), ("X", "2020-04-01"), ("Y", "2020-04-01"))
    f = insider_features(trades, k, 0)
    assert f.buy_value.tolist()[0] == 100 and f.buy_value.tolist()[1] == 107
    assert f.sellers.tolist()[1] == 1 and np.isnan(f.buy_value.tolist()[2])
    assert insider_features(trades, k, 60).buy_value.tolist()[1] == 100  # the March 31 filing is not yet public
    text = pd.DataFrame(dict(ticker=["X"], filed=pd.to_datetime(["2020-02-20"]), similarity=[0.9],
                             words=[110.0], prev_words=[100.0]))
    t = text_features(text, keys(("X", "2020-02-20"), ("X", "2020-02-21")), 0)
    assert np.isnan(t.filing_similarity.iloc[0]) and t.filing_similarity.iloc[1] == 0.9


def test_generator_skips_metrics_without_data():
    gen0 = generator.propose([], {}, 0, 10)
    results = {h["id"]: dict(t=0.1, failed=["signal"]) for h in gen0}
    without = generator.propose(gen0, results, 1, 10, available={"roa", "accruals"})
    assert [h["spec"]["metric"] for h in without] == ["roa"]
    with_alt = generator.propose(gen0, results, 1, 10)
    assert with_alt[0]["spec"]["metric"] == "insider_buying"


def test_only_full_passes_become_new_accounts_and_trades_wait_for_next_close(tmp_path):
    from lab.discovery import accounts
    hyps = [dict(id="a", name="A", spec={}, status="rejected"),
            dict(id="b", name="B", spec={}, status="shadow candidate", holdout=dict(passed=True))]
    added = accounts.promote(hyps, tmp_path)
    assert [c["hypothesis"] for c in added] == ["b"] and accounts.promote(hyps, tmp_path) == []
    scores = {"b": pd.Series({f"T{i}": float(i) for i in range(30)})}
    assert accounts.plan(tmp_path, scores, pd.Timestamp("2026-12-11")) == ["b"]
    assert accounts.plan(tmp_path, scores, pd.Timestamp("2026-12-18")) == []    # same month
    closes = {f"T{i}": 10.0 for i in range(30)}
    accounts.mark(tmp_path, closes, "2026-12-11")                                 # signal day: no trade
    state = json.loads((tmp_path / "b.json").read_text())
    assert state["positions"] == {} and state["pending"]
    accounts.mark(tmp_path, closes, "2026-12-14")
    state = json.loads((tmp_path / "b.json").read_text())
    assert len(state["positions"]) == 20 and "T29" in state["positions"] and "T0" not in state["positions"]
    assert abs(state["history"][-1]["nav"] - 99900.0) < 0.01                      # 10 bps on $100k traded
    assert accounts.mark(tmp_path, closes, "2026-12-14") == {}                    # idempotent per day


def test_new_account_is_listed_on_the_site_without_touching_others(tmp_path):
    from lab.discovery import accounts
    site = tmp_path / "registry.json"
    site.write_text(json.dumps(dict(updated="x", accounts=[dict(key="core", name="Core")])))
    cfg = dict(hypothesis="abc", name="Idea", created="2026-12-19T00:00:00+00:00")
    accounts.list_on_site([cfg], site)
    accounts.list_on_site([cfg], site)
    reg = json.loads(site.read_text())
    assert [a["key"] for a in reg["accounts"]] == ["core", "discovery_abc"]
    assert reg["accounts"][0] == dict(key="core", name="Core")
    assert reg["accounts"][1]["group"] == "discovery" and reg["accounts"][1]["hypothesis_id"] == "abc"


def test_data_family_status_moves_forward_only_with_loaded_data(tmp_path):
    path = tmp_path / "f.json"
    path.write_text(json.dumps(dict(updated="x", families=[dict(key="insider", status="in_preparation", used_by="-"),
                                                          dict(key="estimate_revisions", status="in_preparation")])))
    run.update_families({"roa"}, {"snapshots": 0}, path)
    assert json.loads(path.read_text())["updated"] == "x"
    run.update_families({"insider_buying"}, {"snapshots": 2}, path)
    fams = {f["key"]: f["status"] for f in json.loads(path.read_text())["families"]}
    assert fams == {"insider": "in_use", "estimate_revisions": "collecting"}
