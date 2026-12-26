"""Filed trailing flows for discovery. Never mutate annual facts or legacy scores.

Use exact, contiguous SEC periods and their latest public release. Common-only
dividends, total equity repurchases and R&D excluding acquired in-process costs
are different concepts and cannot fill gaps in the standard fields.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from lab.discovery.panel import FIELDS, MAX_AGE_DAYS, _asof
from phase3.expand import KEY, _join_periods


TARGETS = ("rnd", "buybacks", "dividends")
COLUMNS = KEY + ["start", "filed", "val"]
CACHE = Path("innovation/disclosures.json")


def _annual_cache(inp, path):
    raw = pd.read_json(path, orient="split", convert_dates=False)
    tags = {FIELDS[k][0]: k for k in TARGETS}
    raw = raw.loc[raw.tag.isin(tags)].copy()
    ids = pd.to_numeric(inp.cik.set_index("ticker").cik, errors="coerce")
    same = pd.to_numeric(raw.cik, errors="coerce").eq(raw.ticker.map(ids))
    raw = raw.loc[same.fillna(False)].copy()
    raw["field"] = raw.tag.map(tags)
    for col in ("start", "end", "filed"):
        raw[col] = pd.to_datetime(raw[col], errors="coerce")
    return raw[COLUMNS].assign(kind="annual")


def _first(frame):
    # Direct amounts first on same-date ties. No later amendment can rewrite history.
    return frame.sort_values("filed", kind="stable").drop_duplicates(KEY)


def augment(inp, cache=CACHE):
    """Build a separate table. No labels, prices, future eligibility or inferred zeros."""
    f = inp.facts.loc[inp.facts.field.isin(TARGETS), COLUMNS + ["kind"]].copy()
    if cache is not None:
        f = pd.concat([f, _annual_cache(inp, cache)], ignore_index=True)
    f = f.loc[np.isfinite(f.val) & (f.val >= 0) & (f.filed >= f.end)]
    days = (f.end - f.start).dt.days

    def extract(kind, lo, hi):
        return _first(f.loc[(f.kind == kind) & days.between(lo, hi), COLUMNS])

    annual = extract("annual", 350, 380)
    q = extract("quarter", 80, 100)
    nine = extract("ytd9", 260, 290)
    # Derive Q4 only from an identical fiscal start. Keep the later filing date.
    pair = annual.merge(nine, on=["ticker", "field", "start"], suffixes=("", "_9"))
    pair = pair.loc[(pair.end - pair.end_9).dt.days.between(80, 100) & (pair.val >= pair.val_9)]
    q4 = pair.assign(start=pair.end_9 + pd.Timedelta(days=1), val=pair.val - pair.val_9,
                     filed=pair[["filed", "filed_9"]].max(axis=1))[COLUMNS]
    q = _first(pd.concat([q, q4], ignore_index=True))
    four = q
    for _ in range(3):
        four = _join_periods(four, q)
    # Nine months plus a subsequent quarter, or the prior quarter plus nine months.
    built = pd.concat([four, _join_periods(nine, q), _join_periods(q, nine)], ignore_index=True)
    built = built.loc[(built.end - built.start).dt.days.between(350, 380) & np.isfinite(built.val)]
    flows = _first(pd.concat([annual.assign(derived=False), built.assign(derived=True)],
                             ignore_index=True))
    # Reporting both legs in different fiscal years is not one year's total payout.
    legs = flows[flows.field == "buybacks"].merge(
        flows[flows.field == "dividends"], on=["ticker", "start", "end"], suffixes=("", "_div"))
    cash = legs.assign(field="payout", val=legs.val + legs.val_div,
                       filed=legs[["filed", "filed_div"]].max(axis=1))
    inp.disclosures = pd.concat([flows[COLUMNS], cash[COLUMNS]], ignore_index=True)
    dev = flows[flows.filed < pd.Timestamp("2020-01-01")]
    return {k: dict(direct=int(((dev.field == k) & ~dev.derived).sum()),
                    reconstructed=int(((dev.field == k) & dev.derived).sum()),
                    explicit_zeros=int(((dev.field == k) & ~dev.derived & dev.val.eq(0)).sum()))
            for k in TARGETS}


def enrich_disclosures(panel, inp, lag_days=0):
    wide = _asof(inp.disclosures, panel[["ticker", "date"]], lag_days, MAX_AGE_DAYS, "")
    wide = wide.reindex(columns=[*TARGETS, "payout"])
    result = panel.copy()
    for field in TARGETS:
        result["ttm_" + field] = wide[field]
    result["repurchase_intensity"] = wide.buybacks / panel.assets.where(panel.assets > 0)
    result["reported_payout_yield"] = wide.payout / panel.market_cap.where(panel.market_cap > 0)
    result["research_intensity_strict"] = wide.rnd / panel.assets.where(panel.assets > 0)
    return result


def support(panel):
    """Count newly usable stock-months versus the direct annual panel."""
    out = {}
    for metric in [*("ttm_" + k for k in TARGETS), "repurchase_intensity", "reported_payout_yield", "research_intensity_strict"]:
        valid = panel[metric].notna()
        row = {"coverage": float((valid.groupby(panel.date).sum() /
                                  panel.member_count.groupby(panel.date).first()).mean())}
        if metric.startswith("ttm_"):
            row["new_stock_months"] = int((valid & panel[metric[4:]].isna()).sum())
        out[metric] = row
    return out
