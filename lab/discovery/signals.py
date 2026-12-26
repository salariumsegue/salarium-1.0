"""Signal library and scoring. Every metric states its economic prior sign up front."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

MIN_NAMES = 50


def _avg(a, b):
    return (a + b.fillna(a)) / 2


def _pos(x):
    return x.where(x > 0)


def _ratio(num, den):
    return num / _pos(den)


@dataclass(frozen=True)
class Metric:
    name: str
    family: str
    prior: int                 # +1: higher is expected to outperform
    describe: str
    fn: Callable[[pd.DataFrame], pd.Series]
    cross_sectional: bool = False


def _divergence(p: pd.DataFrame) -> pd.Series:
    roa_change = _ratio(p.net_income, p.assets) - _ratio(p.prev_net_income, p.prev_assets)
    g = pd.DataFrame(dict(date=p.date, a=roa_change, b=p.mom12_1))
    ra = g.groupby("date").a.rank(pct=True)
    rb = g.groupby("date").b.rank(pct=True)
    return ra - rb


def _acceleration(p: pd.DataFrame) -> pd.Series:
    a = _pos(p.assets)
    return (p.net_income_q0 - p.net_income_q4) / a - (p.net_income_q1 - p.net_income_q5) / a


def _incremental_roic(p: pd.DataFrame) -> pd.Series:
    d_assets = p.assets - p.prev_assets
    d_assets = d_assets.where(d_assets.abs() > 0.02 * p.assets)
    return (p.operating_income - p.prev_operating_income) / d_assets.abs() * np.sign(d_assets)


METRICS: dict[str, Metric] = {m.name: m for m in [
    Metric("earnings_acceleration", "earnings", +1,
           "Year-on-year quarterly earnings change, minus the same change one quarter earlier, scaled by assets.",
           _acceleration),
    Metric("earnings_growth", "earnings", +1,
           "Latest quarter's net income less the same quarter a year earlier, scaled by assets.",
           lambda p: (p.net_income_q0 - p.net_income_q4) / _pos(p.assets)),
    Metric("accruals", "cash", -1,
           "Net income minus operating cash flow, over average assets (Sloan accruals).",
           lambda p: (p.net_income - p.cfo) / _pos(_avg(p.assets, p.prev_assets))),
    Metric("cash_profitability", "cash", +1, "Operating cash flow over assets.",
           lambda p: _ratio(p.cfo, p.assets)),
    Metric("fcf_yield", "value", +1, "Operating cash flow less capital spending, over market value.",
           lambda p: (p.cfo - p.capex.fillna(0)) / _pos(p.market_cap)),
    Metric("incremental_roic", "capital", +1,
           "Change in operating income per dollar of change in assets over the last fiscal year.",
           _incremental_roic),
    Metric("asset_growth", "capital", -1, "Growth in total assets over the last fiscal year.",
           lambda p: _ratio(p.assets, p.prev_assets) - 1),
    Metric("capex_intensity", "capital", -1, "Capital spending over assets.",
           lambda p: _ratio(p.capex, p.assets)),
    Metric("shareholder_yield", "capital", +1, "Buybacks plus dividends over market value.",
           lambda p: (p.buybacks.fillna(0) + p.dividends.fillna(0)) / _pos(p.market_cap)),
    Metric("fundamental_momentum_divergence", "divergence", +1,
           "Rank of the change in return on assets minus rank of 12-1 month price momentum.",
           _divergence, cross_sectional=True),
    Metric("roa", "profitability", +1, "Net income over assets.", lambda p: _ratio(p.net_income, p.assets)),
    Metric("gross_profitability", "profitability", +1, "Gross profit over assets.",
           lambda p: _ratio(p.gross_profit, p.assets)),
    Metric("operating_profitability", "profitability", +1, "Operating income over assets.",
           lambda p: _ratio(p.operating_income, p.assets)),
    Metric("roa_change", "profitability", +1, "Change in return on assets over the fiscal year.",
           lambda p: _ratio(p.net_income, p.assets) - _ratio(p.prev_net_income, p.prev_assets)),
    Metric("margin_change", "profitability", +1, "Change in operating margin over the fiscal year.",
           lambda p: _ratio(p.operating_income, p.revenue) - _ratio(p.prev_operating_income, p.prev_revenue)),
    Metric("asset_turnover", "efficiency", +1, "Revenue over average assets.",
           lambda p: p.revenue / _pos(_avg(p.assets, p.prev_assets))),
    Metric("turnover_change", "efficiency", +1, "Change in revenue over assets.",
           lambda p: _ratio(p.revenue, p.assets) - _ratio(p.prev_revenue, p.prev_assets)),
    Metric("revenue_growth", "growth", +1, "Fiscal-year revenue growth.",
           lambda p: _ratio(p.revenue, p.prev_revenue) - 1),
    Metric("earnings_yield", "value", +1, "Net income over market value.",
           lambda p: p.net_income / _pos(p.market_cap)),
    Metric("book_to_market", "value", +1, "Shareholders' equity over market value.",
           lambda p: _ratio(p.equity, p.market_cap)),
    Metric("sales_to_price", "value", +1, "Revenue over market value.",
           lambda p: p.revenue / _pos(p.market_cap)),
    Metric("leverage", "balance_sheet", -1, "Total liabilities over assets.",
           lambda p: _ratio(p.liabilities, p.assets)),
    Metric("liquidity", "balance_sheet", +1, "Current assets over current liabilities.",
           lambda p: _ratio(p.current_assets, p.current_liabilities)),
    Metric("cash_to_assets", "balance_sheet", +1, "Cash over assets.", lambda p: _ratio(p.cash, p.assets)),
    Metric("insider_buying", "insider", +1,
           "Open-market purchases by officers and directors over the last 180 days, over market value.",
           lambda p: p.buy_value / _pos(p.market_cap)),
    Metric("insider_breadth", "insider", +1,
           "Number of distinct insiders buying minus number selling over the last 180 days.",
           lambda p: p.buyers - p.sellers),
    Metric("insider_net", "insider", +1,
           "Insider purchases minus sales over the last 180 days, over market value.",
           lambda p: (p.buy_value - p.sell_value) / _pos(p.market_cap)),
    Metric("filing_similarity", "language", +1,
           "Similarity of the latest 10-K's wording to the previous year's; companies that change little have done better (Cohen, Malloy and Nguyen).",
           lambda p: p.filing_similarity),
    Metric("filing_length_change", "language", -1,
           "Log change in the latest 10-K's length versus the previous year's.",
           lambda p: p.filing_length_change),
    Metric("rnd_intensity", "investment", +1, "Research and development spending over assets.",
           lambda p: _ratio(p.rnd, p.assets)),
]}
from lab.discovery.frontier import IDEAS, readiness
for key,(family,description) in IDEAS.items():
    METRICS[key]=Metric(key,family,1,description,lambda p,k=key:p[k])

# These stricter inputs deliberately do not inherit legacy zero-filled payout rules.
for key, family, description in (
    ("repurchase_intensity", "capital", "Reported common-stock repurchases per dollar of assets."),
    ("reported_payout_yield", "capital", "Matched and reported dividends and repurchases per market dollar."),
    ("research_intensity_strict", "investment", "Reported trailing research spending per dollar of assets."),
):
    METRICS[key] = Metric(key, family, 1, description, lambda p, k=key: p[k])

CONTROLS = [ "size", "mom12_1", "rev1m", "vol60", "beta"]


def with_controls(p: pd.DataFrame) -> pd.DataFrame:
    p = p.copy()
    p["size"] = np.log(p.market_cap.where(p.market_cap > 0))
    return p


def cs_rank(values: pd.Series, dates: pd.Series) -> pd.Series:
    """Cross-sectional percentile rank, centred on zero."""
    return values.groupby(dates).rank(pct=True) - 0.5


def canonical(spec: dict) -> str:
    return json.dumps(spec, sort_keys=True, separators=(",", ":"))


def spec_id(spec: dict) -> str:
    return hashlib.sha256(canonical(spec).encode()).hexdigest()[:12]


def neutralize(score: pd.Series, panel: pd.DataFrame, controls: list[str]) -> pd.Series:
    """Residual of the score on ranked controls, date by date."""
    if not controls:
        return score
    X = pd.concat({c: cs_rank(panel[c], panel.date) for c in controls}, axis=1)
    out = pd.Series(np.nan, index=score.index)
    for _, idx in panel.groupby("date").groups.items():
        y = score.loc[idx]
        x = X.loc[idx]
        ok = y.notna() & x.notna().all(axis=1)
        if ok.sum() < MIN_NAMES:
            continue
        A = np.column_stack([np.ones(ok.sum()), x[ok].to_numpy()])
        beta, *_ = np.linalg.lstsq(A, y[ok].to_numpy(), rcond=None)
        out.loc[y[ok].index] = y[ok].to_numpy() - A @ beta
    return out


def available_metrics(panel: pd.DataFrame) -> set[str]:
    """Metrics whose inputs exist in this panel."""
    ok = {k for k,n in readiness(panel).items() if n>=12}
    for name, m in METRICS.items():
        if name in IDEAS:
            continue
        try:
            m.fn(panel.head(200))
            ok.add(name)
        except (AttributeError, KeyError):
            continue
    return ok


def metric_score(panel: pd.DataFrame, name: str, sign: int) -> pd.Series:
    raw = METRICS[name].fn(panel).replace([np.inf, -np.inf], np.nan)
    return sign * cs_rank(raw, panel.date)


def score(panel: pd.DataFrame, spec: dict, ic_history: dict[str, pd.Series] | None = None) -> pd.Series:
    """Signal value for every panel row. Higher = expected to outperform."""
    kind = spec["kind"]
    if kind == "single":
        s = metric_score(panel, spec["metric"], spec["sign"])
    elif kind == "composite":
        parts = pd.concat([metric_score(panel, m, sg) for m, sg in spec["parts"]], axis=1)
        s = parts.mean(axis=1, skipna=False)
        s = cs_rank(s, panel.date)
    elif kind == "mechanism":
        from lab.discovery.adaptive import mechanism
        s = mechanism(panel, spec)
    elif kind == "ml":
        from lab.discovery.adaptive import predict
        s = predict(panel, spec)
    elif kind == "timing":
        s = timed_composite(panel, spec, ic_history or {})
    else:
        raise ValueError(kind)
    return neutralize(s, panel, spec.get("neutralize", []))


def timed_composite(panel: pd.DataFrame, spec: dict, ic_history: dict[str, pd.Series]) -> pd.Series:
    """Weights each pool member by its trailing mean IC, using only outcomes already settled.

    A month-end signal's 21-session outcome settles about one month later, so the
    weight for date t uses ICs from dates at least two months before t.
    """
    lookback = spec.get("lookback", 12)
    dates = sorted(panel.date.unique())
    parts, weights = {}, {}
    for m, sg in spec["pool"]:
        key = f"{m}:{sg}"
        parts[key] = metric_score(panel, m, sg)
        hist = ic_history.get(key, pd.Series(dtype=float)).sort_index()
        w = {}
        for i, d in enumerate(dates):
            past = hist[hist.index <= dates[i - 2]] if i >= 2 else hist.iloc[:0]
            past = past.iloc[-lookback:]
            w[d] = max(float(past.mean()), 0.0) if len(past) >= lookback // 2 else 0.0
        weights[key] = panel.date.map(w)
    num = sum(parts[k].fillna(0) * weights[k] for k in parts)
    den = sum(weights[k] * parts[k].notna() for k in parts)
    s = num / den.where(den > 0)
    return cs_rank(s, panel.date)


def ic_series(score_: pd.Series, panel: pd.DataFrame, target: str = "fwd") -> pd.Series:
    """Monthly Spearman rank correlation between signal and forward return."""
    df = pd.DataFrame(dict(date=panel.date, s=score_, r=panel[target])).dropna()
    out = {}
    for d, g in df.groupby("date"):
        if len(g) >= MIN_NAMES:
            out[d] = g.s.rank().corr(g.r.rank())
    return pd.Series(out, dtype=float).sort_index()


def nw_t(x: pd.Series, lags: int = 2) -> float:
    x = pd.Series(x).dropna().to_numpy()
    n = len(x)
    if n < 12:
        return float("nan")
    e = x - x.mean()
    s = e @ e / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    se = np.sqrt(max(s, e @ e / n) / n)
    return float(x.mean() / se) if se > 0 else float("nan")
