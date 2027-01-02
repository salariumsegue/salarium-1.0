"""Adversarial validator: tries to break every hypothesis before anyone believes it.

The generator never sees this module's holdout results. A hypothesis reaches the
sealed holdout only after it survives every discovery-window attack; each
opening is logged and counted. Nothing here can promote a strategy.
"""
from __future__ import annotations

from math import erf, sqrt

import numpy as np
import pandas as pd

from lab.discovery.signals import CONTROLS, ic_series, neutralize, nw_t, score

PLACEBO_DRAWS = 200
COST_BPS = (25, 50)


def _norm_sf(z: float) -> float:
    return 0.5 * (1 - erf(z / sqrt(2)))


def bonferroni_critical(trials: int, alpha: float = 0.05) -> float:
    """Two-sided normal critical value at alpha / trials, never below 3.0 (Harvey, Liu and Zhu)."""
    target = alpha / max(trials, 1) / 2
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _norm_sf(mid) > target else (lo, mid)
    return max(3.0, hi)


def _window(s: pd.Series, start: str, end: str) -> pd.Series:
    return s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def _attack(name, passed, value, threshold, detail):
    return dict(name=name, passed=bool(passed), value=None if value is None or not np.isfinite(value)
                else round(float(value), 4), threshold=threshold, detail=detail)


def placebo_p(score_: pd.Series, panel: pd.DataFrame, observed: float, seed: int, *, diagnostics=None) -> float:
    """Pairs each month's signal with another month's returns, ticker by ticker."""
    rng = np.random.default_rng(seed)
    s = pd.DataFrame(dict(date=panel.date, ticker=panel.ticker, s=score_, r=panel.fwd)).dropna()
    by_date = {d: g.set_index("ticker") for d, g in s.groupby("date")}
    dates = list(by_date)
    if diagnostics is not None:
        diagnostics.update(months=len(dates), draws=[], review=True)
    if len(dates) < 24:
        return float("nan")
    ranks = {d: (g.s.rank(), g.r.rank()) for d, g in by_date.items()}
    if diagnostics is not None:
        persistence = []
        for left, right in zip(dates, dates[1:]):
            if pd.Timestamp(right).to_period("M") != pd.Timestamp(left).to_period("M") + 1:
                continue
            pair = pd.concat([by_date[left].s, by_date[right].s], axis=1, join="inner")
            if len(pair) >= 50 and pair.nunique().min() > 1:
                persistence.append(pair.iloc[:, 0].rank().corr(pair.iloc[:, 1].rank()))
        diagnostics.update(rank_persistence=float(np.median(persistence)) if persistence else None,
                           pairs=len(persistence), empty_draws=0, undefined_draws=0, review=False)
    draws = []
    for _ in range(PLACEBO_DRAWS):
        perm = rng.permutation(len(dates))
        vals, sizes = [], []
        for i, d in enumerate(dates):
            sr = ranks[d][0]
            rr = by_date[dates[perm[i]]].r
            j = sr.index.intersection(rr.index)
            sizes.append(len(j))
            if len(j) >= 50:
                vals.append(sr[j].rank().corr(rr[j].rank()))
        draws.append(np.mean(vals) if vals else 0.0)
        if diagnostics is not None:
            finite = int(np.isfinite(vals).sum())
            diagnostics["draws"].append(dict(median_overlap=float(np.median(sizes)),
                                              eligible=len(vals), valid=finite))
            diagnostics["empty_draws"] += int(not vals)
            diagnostics["undefined_draws"] += int(not np.isfinite(draws[-1]))
            if not vals or finite != len(vals) or not np.isfinite(draws[-1]):
                diagnostics["review"] = True
    draws = np.abs(np.array(draws))
    return float((1 + (draws >= abs(observed)).sum()) / (1 + len(draws)))


def long_short(score_: pd.Series, panel: pd.DataFrame, bps: float) -> pd.Series:
    """Top-minus-bottom quintile, equal weight, monthly, net of turnover costs."""
    df = pd.DataFrame(dict(date=panel.date, ticker=panel.ticker, s=score_, r=panel.fwd)).dropna(subset=["s"])
    prev = pd.Series(dtype=float)
    out = {}
    for d, g in df.groupby("date"):
        if len(g) < 50:
            continue
        q = g.s.rank(pct=True)
        long, short = g[q > 0.8], g[q <= 0.2]
        if long.empty or short.empty:   # heavy ties (for example, most firms with no insider buying)
            continue
        if long.r.isna().any() or short.r.isna().any():
            return pd.Series(dtype=float)  # no passing cost test without exit marks
        w = pd.concat([pd.Series(1 / len(long), index=long.ticker.values),
                       pd.Series(-1 / len(short), index=short.ticker.values)])
        turnover = w.sub(prev, fill_value=0).abs().sum()
        out[d] = long.r.mean() - short.r.mean() - turnover * bps / 1e4
        prev = w
    return pd.Series(out, dtype=float)


def signal_coverage(signal: pd.Series, window: pd.DataFrame) -> float:
    """Use point-in-time membership, not just surviving rows, as denominator."""
    if window.empty:
        return 0.0
    valid = signal.notna()
    if "member_count" in window:
        counts = window.groupby("date").member_count.first()
        return float((valid.groupby(window.date).sum() / counts).mean())
    return float(valid.groupby(window.date).mean().mean())


def attack(spec: dict, panels: dict[str, pd.DataFrame], protocol: dict, trials: int,
           ic_history: dict | None = None) -> dict:
    """Run every discovery-window attack. Returns metrics, attacks and the verdict."""
    d0, d1 = protocol["discovery"]
    panels = {k: v[v.exit_date <= pd.Timestamp(d1)] if "exit_date" in v else v
              for k,v in panels.items() if v is not None}
    pit = panels["pit"]
    window = pit[(pit.date >= pd.Timestamp(d0)) & (pit.date <= pd.Timestamp(d1))]
    s = score(window, spec, ic_history)
    ic = ic_series(s, window)
    mean, t = float(ic.mean()) if len(ic) else float("nan"), nw_t(ic)
    coverage = signal_coverage(s, window)
    attacks = []
    attacks.append(_attack("coverage", coverage >= 0.5, coverage, ">= 0.50",
                           "Share of point-in-time members with a usable value"))
    attacks.append(_attack("signal", np.isfinite(t) and t >= 2.0, t, ">= 2.0",
                           f"Newey-West t of mean monthly rank IC ({mean:+.4f}) over {len(ic)} months"))
    crit = bonferroni_critical(trials)
    attacks.append(_attack("multiple_testing", np.isfinite(t) and t >= crit, t, f">= {crit:.2f}",
                           f"Bonferroni across all {trials} hypotheses tried so far, floor 3.0"))
    placebo_details = None
    if np.isfinite(mean) and len(ic) >= 24:
        placebo_details = {}
        p = placebo_p(s, window, mean, seed=int(spec_hash_int(spec)), diagnostics=placebo_details)
        attacks.append(_attack("placebo", p <= 0.05, p, "<= 0.05",
                               f"Share of {PLACEBO_DRAWS} month-shuffled placebos at least as strong"))
        years = sorted({d.year for d in ic.index})
        worst, share = float("inf"), 0.0
        total = ic.sum()
        for y in years:
            rest = ic[[d.year != y for d in ic.index]]
            worst = min(worst, np.sign(mean) * nw_t(rest))
            if total:
                share = max(share, ic[[d.year == y for d in ic.index]].sum() / total)
        attacks.append(_attack("leave_one_year_out", worst >= 1.5 and share <= 0.5, worst,
                               ">= 1.5 and no year > 50% of IC",
                               f"Weakest t with one year removed; largest single-year share {share:.0%}"))
    elif spec["kind"] in {"mechanism", "ml"}:
        # Insufficient history cannot bypass the two attacks above.
        for gate in ("placebo", "leave_one_year_out"):
            attacks.append(_attack(gate, False, None, ">= 24 months", "Not enough eligible months"))
    neutral = neutralize(s, with_size(window), CONTROLS)
    nic = ic_series(neutral, window)
    kept = float(nic.mean() / mean) if mean else float("nan")
    attacks.append(_attack("factor_controls", nw_t(nic) >= 2.0 and kept >= 0.5, nw_t(nic),
                           "t >= 2.0 and >= 50% of IC kept",
                           f"After removing size, 12-1 momentum, 1-month reversal, volatility and beta; kept {kept:.0%}"))
    lag = panels.get("lag")
    if lag is not None:
        lw = lag[(lag.date >= pd.Timestamp(d0)) & (lag.date <= pd.Timestamp(d1))]
        lic = ic_series(score(lw, spec, ic_history), lw)
        ratio = float(lic.mean() / mean) if mean else float("nan")
        attacks.append(_attack("filing_delay", ratio >= 0.33, ratio, ">= 0.33",
                               f"IC with filings delayed {protocol['lag_days']} more days, as a share of the original"))
    for bps in COST_BPS:
        ls = long_short(s, window, bps)
        attacks.append(_attack(f"costs_{bps}bps", nw_t(ls) >= 1.0 and ls.mean() > 0, nw_t(ls), "t >= 1.0",
                               f"Top-minus-bottom quintile, {bps} bps per unit turnover; mean {ls.mean():+.4f} a month"))
    surv = panels.get("survivor")
    if surv is not None:
        sw = surv[(surv.date >= pd.Timestamp(d0)) & (surv.date <= pd.Timestamp(d1))]
        sic = ic_series(score(sw, spec, ic_history), sw)
        gap = float(sic.mean() - mean)
        attacks.append(_attack("survivorship", not (mean <= 0 < sic.mean()) and gap <= 0.01, gap, "<= 0.01",
                               f"IC on today's members minus IC on point-in-time members ({sic.mean():+.4f} vs {mean:+.4f})"))
    reused = protocol.get("reused_tickers", [])
    if reused:
        keep = ~window.ticker.isin(reused)
        ric = ic_series(s[keep], window[keep])
        attacks.append(_attack("ticker_mapping", np.sign(ric.mean()) == np.sign(mean), float(ric.mean()),
                               "same sign", "IC without removed members whose filings were matched by current ticker"))
    from lab.discovery.adaptive import state_report
    failed = [a["name"] for a in attacks if not a["passed"]]
    return dict(ic_mean=round(mean, 5) if np.isfinite(mean) else None,
                t=round(t, 3) if np.isfinite(t) else None, months=len(ic), coverage=round(coverage, 3),
                attacks=attacks, failed=failed, survived=not failed, placebo_diagnostics=placebo_details,
                by_state=state_report(ic, window), controlled_by_state=state_report(nic, window),
                ic_by_year={str(y): round(float(v), 5) for y, v in ic.groupby(ic.index.year).mean().items()})


def holdout(spec: dict, panels: dict[str, pd.DataFrame], protocol: dict, ic_history: dict | None = None) -> dict:
    """Opens the sealed window once. Preregistered rule: same sign and Newey-West t >= 2."""
    h0, h1 = protocol["holdout"]
    pit = panels["pit"]
    w = pit[(pit.date >= pd.Timestamp(h0)) & (pit.date <= pd.Timestamp(h1))]
    if "exit_date" in w:
        w = w[w.exit_date <= pd.Timestamp(h1)]
    if spec["kind"] == "ml":
        from lab.discovery.adaptive import predict
        signal = predict(w.drop(columns="fwd"), spec, development=pit)
    else:
        signal = score(w, spec, ic_history)
    ic = ic_series(signal, w)
    t = nw_t(ic)
    return dict(ic_mean=round(float(ic.mean()), 5), t=round(t, 3), months=len(ic),
                passed=bool(np.isfinite(t) and t >= 2.0))


def with_size(p: pd.DataFrame) -> pd.DataFrame:
    if "size" in p:
        return p
    p = p.copy()
    p["size"] = np.log(p.market_cap.where(p.market_cap > 0))
    return p


def spec_hash_int(spec: dict) -> int:
    from lab.discovery.signals import spec_id
    return int(spec_id(spec), 16) % (2**32)
