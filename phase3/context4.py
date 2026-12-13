"""Exploratory, pre-2020 SEC disclosure and market-stress diagnostics."""
import numpy as np
import pandas as pd

from phase3.models import END, residual


def _stress(spy):
    """Only previous closes. Compare 21-session volatility to its prior year."""
    history = spy.loc[spy.index < END].sort_index()
    vol = history.where(history > 0).pct_change(fill_method=None).rolling(21).std().shift()
    reference = vol.shift().rolling(252).median()
    return (vol > reference).astype("boolean").where(vol.notna() & reference.notna())


def _speed(facts, keys):
    """Negative calendar days to first annual revenue disclosure, higher = faster."""
    x = facts.loc[(facts.field == "revenue") & (facts.kind == "annual")
                  & (facts.filed < END) & (facts.end <= facts.filed),
                  ["ticker", "end", "filed"]].copy()
    if x.empty:
        return pd.Series(np.nan, index=keys.index)
    x = x.sort_values(["filed", "end"]).drop_duplicates(["ticker", "end"])
    # A tardy comparison for an older fiscal year must not replace the current one.
    x = x[x.end == x.groupby("ticker").end.cummax()]
    keys = keys[["ticker", "date"]].assign(row_id=np.arange(len(keys)))
    h = pd.merge_asof(keys.sort_values("date"), x, by="ticker", left_on="date",
                      right_on="filed", allow_exact_matches=False).sort_values("row_id")
    days = (h.end - h.filed).dt.days.where((h.date - h.end).dt.days <= 456)
    return pd.Series(days.to_numpy(), index=keys.index)


def _summarize(observations):
    def stats(high):
        values = [v for flag, v in observations if flag == high]
        return dict(months=len(values), mean_ic=float(np.mean(values)) if values else None)

    high, normal = stats(True), stats(False)
    gap = None
    if min(high["months"], normal["months"]) >= 12:
        gap = high["mean_ic"] - normal["mean_ic"]
    return dict(high=high, normal=normal, high_minus_normal=gap)


def investigate(inp, sample):
    """No fitted thresholds or trading rules. Report all candidate interactions."""
    if not ((sample.date < sample.exit_date) & (sample.exit_date < END)).fillna(False).all():
        raise ValueError("Unsettled or sealed outcome in context analysis")
    if sample.duplicated(["date", "ticker"]).any():
        raise ValueError("Duplicate company-month")
    p = sample.loc[sample.date >= pd.Timestamp("2015-01-01")].reset_index(drop=True)
    p["stress"] = p.date.map(_stress(inp.prices.SPY))
    p["reporting_speed"] = _speed(inp.facts, p)
    names = ["reporting_speed", "cash_return"]
    if "filing_similarity" in p:
        names.append("filing_similarity")
    if {"buyers", "sellers"} <= set(p.columns):
        p["insider_breadth"] = p.buyers - p.sellers
        names.append("insider_breadth")
    signals = {}
    for name in names:
        panel = p.loc[np.isfinite(p[name]) & p.stress.notna()].copy()
        panel = panel[panel.groupby(["date", "sector"]).ticker.transform("size") >= 5]
        observations = []
        missing = 0
        for _, frame in panel.groupby("date"):
            if len(frame) < 50:
                continue
            # Skip the entire month rather than change membership using future marks.
            if not np.isfinite(frame.fwd).all():
                missing += 1
                continue
            score, outcome = residual(frame, frame[name]), residual(frame, frame.fwd)
            if min(score.std(), outcome.std()) > 1e-9:
                observations.append((bool(frame.stress.iloc[0]),
                                     float(np.corrcoef(score, outcome)[0, 1])))
        signals[name] = dict(**_summarize(observations), months_missing_exit=missing,
                             eligible_rows=len(panel))
    return dict(regime="Prior 21-session SPY volatility above its preceding 252-session median",
                scope="2015–2019 development only. Descriptive market proxy, no significance claim.",
                method="Mean monthly sector and risk residual rank IC. Gap requires 12 months per state.",
                reporting_speed="Negative days from fiscal year-end to first annual revenue disclosure",
                unavailable=sorted({"filing_similarity", "insider_breadth"} - set(names)),
                signals=signals, promotion=False)
