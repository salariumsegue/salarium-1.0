"""Point-in-time features from insider trades and 10-K language.

Both count from the day after the SEC filing date (plus any stress delay), the
same rule as the financial statements. Insider values cover only issuers whose
filings could be matched to a CIK; for them, no trades in the window is a real
zero, not missing data.
"""
from __future__ import annotations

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
    t = t.dropna(subset=["filed", "shares"])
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


def insider_features(trades: pd.DataFrame, keys: pd.DataFrame, lag_days: int) -> pd.DataFrame:
    """Trailing 180-day open-market purchases and sales known on each date."""
    known = trades.filed + pd.Timedelta(days=1 + lag_days)
    out = []
    for d, idx in keys.groupby("date").groups.items():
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
