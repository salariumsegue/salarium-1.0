"""Gen 7 onward. Proposal support and model fitting are separate operations."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lab.discovery.signals import CONTROLS, cs_rank, metric_score, nw_t

TRAIN_START = pd.Timestamp("2012-01-01")
LOCK = pd.Timestamp("2020-01-01")
FIRST_TEST = 2014
MIN_MONTHS = 18


def with_state(panel, spy):
    # Compare trailing volatility with the preceding year, never the whole sample.
    daily = spy.sort_index().pct_change(fill_method=None)
    vol = daily.rolling(21, min_periods=21).std()
    prior = vol.shift(1).rolling(252, min_periods=252).median()
    state = vol.gt(prior).astype(float).where(vol.notna() & prior.notna())
    return panel.assign(stress=panel.date.map(state))


def features(panel, spec):
    return pd.DataFrame({key: metric_score(panel, key, sign)
                         for key, sign in spec["parts"]}, index=panel.index)


def unexplained(driver, panel):
    """Remove the largest contemporaneous rank exposure, selected anew each month."""
    ranked = pd.DataFrame({k: cs_rank(panel[k], panel.date) for k in CONTROLS})
    residual = pd.Series(np.nan, index=panel.index)
    for _, idx in panel.groupby("date").groups.items():
        values = driver.loc[idx]
        fits = []
        for key in CONTROLS:
            x = ranked.loc[idx, key]
            valid = x.notna() & values.notna()
            if valid.sum() < 50:
                continue
            z = x[valid] - x[valid].mean()
            y = values[valid] - values[valid].mean()
            if (z @ z) > 0 and (y @ y) > 0:
                corr = (z @ y) / np.sqrt((z @ z) * (y @ y))
                fits.append((abs(corr), y - z * ((z @ y) / (z @ z))))
        if fits:
            _, best = max(fits, key=lambda fit: fit[0])
            residual.loc[best.index] = best
    return cs_rank(residual, panel.date)


def mechanism(panel, spec):
    x = features(panel, spec)
    a, b = (x.iloc[:, j] for j in range(2))
    op = spec["operator"]
    if op == "joint":
        # A low rank in either leg limits the thesis.
        raw = np.minimum(a, b)
    elif op == "reinforce":
        # Amplify the primary signal only if confirmation is strong.
        raw = a * (1 + b)
    elif op == "residual":
        raw = unexplained(a, panel) * (1 + b)
    elif op == "rotation":
        # Keep both legs in both states. The first gets more weight in stress.
        weight = panel.stress * .5 + .25
        raw = a * weight + b * (1 - weight)
    else:
        raise ValueError("Unknown economic mechanism")
    return cs_rank(raw, panel.date)


def learner(name):
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    if name == "forest":
        return RandomForestRegressor(n_estimators=48, max_depth=4, min_samples_leaf=80,
                                     max_features=.75, n_jobs=1, random_state=73)
    if name == "boost":
        return GradientBoostingRegressor(n_estimators=32, learning_rate=.05, max_depth=2,
                                         min_samples_leaf=80, random_state=73)
    raise ValueError("Unknown learner")


def model_matrix(panel, spec):
    x = features(panel, spec)
    x["stress"] = panel.stress
    return x.replace([np.inf, -np.inf], np.nan)


def support(panel, spec):
    """Upper bound on score availability. Cannot train or read any outcomes."""
    if spec["kind"] != "ml":
        return mechanism(panel, spec)
    x = model_matrix(panel, spec)
    complete = x.notna().all(axis=1)
    mask = pd.Series(False, index=panel.index)
    for year in sorted(set(panel.date.dt.year)):
        if year < FIRST_TEST:
            continue
        cutoff = min(pd.Timestamp(year=year, month=1, day=1), LOCK)
        fit = complete & (panel.date >= TRAIN_START) & (panel.date < cutoff) & (panel.exit_date < cutoff)
        if panel.loc[fit, "date"].nunique() >= MIN_MONTHS:
            mask |= complete & (panel.date.dt.year == year)
    return pd.Series(1., index=panel.index).where(mask)


def predict(panel, spec, *, development=None):
    """One expanding fit each January. All post-discovery predictions use one frozen fit."""
    src = panel if development is None else development
    # Filter BEFORE ranking labels. A sealed or unsettled return must never enter training.
    src = src[(src.date >= TRAIN_START) & (src.date < LOCK) & (src.exit_date < LOCK)]
    x = model_matrix(panel, spec)
    train_x = model_matrix(src, spec)
    usable = train_x.notna().all(axis=1) & np.isfinite(src.fwd)
    out = pd.Series(np.nan, index=panel.index, dtype=float)
    blocks = panel.date.dt.year.clip(upper=LOCK.year)
    for year in sorted(blocks.unique()):
        if year < FIRST_TEST:
            continue
        cutoff = pd.Timestamp(year=year, month=1, day=1)
        train = usable & (src.date < cutoff) & (src.exit_date < cutoff)
        test = blocks.eq(year) & x.notna().all(axis=1)
        if not test.any() or src.loc[train, "date"].nunique() < MIN_MONTHS:
            continue
        dates = src.loc[train, "date"]
        y = cs_rank(src.loc[train, "fwd"], dates)
        weights = 1. / dates.groupby(dates).transform("size")
        model = learner(spec["model"])
        model.fit(train_x.loc[train], y, sample_weight=weights / weights.mean())
        out.loc[test] = model.predict(x.loc[test])
    return cs_rank(out, panel.date)


def state_report(ic, window):
    """Descriptive slices only. Never used to pass a candidate or choose a sign."""
    if "stress" not in window:
        return {}
    state = window.groupby("date").stress.first().reindex(ic.index)
    def summarize(sample):
        sample = sample.dropna()
        t = nw_t(sample)
        return {"months": len(sample), "mean_ic": round(float(sample.mean()), 6) if len(sample) else None,
                "t": round(float(t), 3) if np.isfinite(t) else None}
    return {k: summarize(ic[state.eq(v)]) for k,v in (("high_volatility",1), ("low_volatility",0))}
