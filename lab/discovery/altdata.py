"""Point-in-time features from insider trades and 10-K language.

Both count from the day after the SEC filing date (plus any stress delay), the
same rule as the financial statements. Insider values cover only issuers whose
filings could be matched to a CIK. Discovery also requires a complete archive
for the full window before counting the absence of a trade as zero.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

WINDOW_DAYS = 180
TEXT_MAX_AGE = 456


def load_insider(path: Path, cik: pd.DataFrame) -> pd.DataFrame | None:
    if not path.exists():
        return None
    t = pd.read_csv(path, dtype={"owner": "string", "relationship": "string"})
    t["filed"] = pd.to_datetime(t.filed, errors="coerce")
    t = t.dropna(subset=["filed"])
    t["value"] = t.shares.abs() * t.price.where(t.price > 0)
    m = cik[cik.cik.astype(str) != ""][["ticker", "cik"]].astype({"cik": int})
    return t.merge(m, on="cik")


def load_text(folder: Path, cik: pd.DataFrame) -> pd.DataFrame | None:
    parts = sorted(folder.glob("filing_text_*.csv"))
    if not parts:
        return None
    t = pd.concat([pd.read_csv(p) for p in parts], ignore_index=True)
    t["filed"] = pd.to_datetime(t.filed, errors="coerce")
    t = t.dropna(subset=["filed"]).drop_duplicates("accession")
    m = cik[cik.cik.astype(str) != ""][["ticker", "cik"]].astype({"cik": int})
    return t.merge(m, on="cik")


def filing_quarters(folder: Path | None) -> frozenset:
    """Missing or inconsistent archive metadata cannot establish an absence of trades."""
    if folder is None:
        return frozenset()
    try:
        m = json.loads((folder / "manifest_insider.json").read_text())
        missing = {pd.Period(q, freq="Q") for q in m["missing"]}
        quarters = frozenset(pd.period_range(m["first"], m["last"], freq="Q")) - missing
        if len(quarters) != m["quarters"]:
            return frozenset()
        return quarters
    except (KeyError, ValueError, TypeError, OSError):
        return frozenset()


def insider_features(trades: pd.DataFrame, keys: pd.DataFrame, lag_days: int,
                     quarters: frozenset | None = None) -> pd.DataFrame:
    """Trailing 180-day open-market purchases and sales known on each date."""
    known = trades.filed + pd.Timedelta(days=1 + lag_days)
    out = []
    for d, idx in keys.groupby("date").groups.items():
        if quarters is not None:
            end = d - pd.Timedelta(days=lag_days + 1)
            start = end - pd.Timedelta(days=WINDOW_DAYS - 1)
            if not quarters.issuperset(pd.period_range(start, end, freq="Q")):
                out.append(pd.DataFrame(np.nan, index=idx,
                                        columns=["buy_value", "sell_value", "buyers", "sellers"]))
                continue
        covered = set(trades.loc[known <= d, "ticker"])
        w = trades[(known <= d) & (known > d - pd.Timedelta(days=WINDOW_DAYS))]
        buys, sells = w[w.code == "P"], w[w.code == "S"]
        g = pd.DataFrame(dict(
            buy_value=buys.groupby("ticker").value.sum(),
            sell_value=sells.groupby("ticker").value.sum(),
            buyers=buys.groupby("ticker").owner.nunique(),
            sellers=sells.groupby("ticker").owner.nunique()))
        k = keys.loc[idx]
        f = g.reindex(k.ticker).fillna(0.0)
        f.index = idx
        for legs, amount, owners in ((buys, "buy_value", "buyers"), (sells, "sell_value", "sellers")):
            # Missing details on a reported trade cannot support an aggregate zero.
            for field, output in (("value", amount), ("owner", owners)):
                unknown = legs.loc[legs[field].isna(), "ticker"]
                f.loc[k.ticker.isin(unknown), output] = np.nan
        f[~k.ticker.isin(covered).to_numpy()] = np.nan
        out.append(f)
    return pd.concat(out).reindex(keys.index)


def text_features(text: pd.DataFrame, keys: pd.DataFrame, lag_days: int) -> pd.DataFrame:
    """Latest 10-K language change public on each date."""
    t = text.copy()
    t["known"] = t.filed + pd.Timedelta(days=1 + lag_days)
    t = t.sort_values("known")
    left = keys.reset_index().sort_values("date")
    hit = pd.merge_asof(left, t[["ticker", "known", "filed", "similarity", "words", "prev_words"]],
                        left_on="date", right_on="known", by="ticker", direction="backward")
    hit = hit.set_index("index").reindex(keys.index)
    fresh = (hit.date - hit.filed).dt.days <= TEXT_MAX_AGE
    return pd.DataFrame(dict(filing_similarity=hit.similarity.where(fresh),
                             filing_length_change=np.log(hit.words / hit.prev_words).where(fresh)),
                        index=keys.index)
