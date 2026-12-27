"""Collect dated candidate histories. No forecast, model, or research ledger access."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import numpy as np
import yfinance as yf

from phase3.archive4 import bounded
from scripts.audit_secondary_prices import ARCHIVE, extract
from src.data_sources.yahoo_market_data import reshape_yahoo_download

# Historical company, current quote, issuer, name-change notice.
# These post-2019 identity links are for retrieving prices, never a predictor.
SEC = "https://www.sec.gov/Archives/edgar/data/"
LINKS = {
    "GPS": ("GAP", 39911, "39911/000003991125000029/gap-20250201.htm"),
    "FII": ("FHI", 1056288, "1056288/000105628822000010/fhi-20211231.htm"),
    "FBHS": ("FBIN", 1519751, "1519751/000119312522306146/d420098d8k.htm"),
    "LB": ("BBWI", 701985, "701985/000114036121023926/nt10022999x10_ex99-1.htm"),
}
# Do not use the current ticker LB to identify L Brands.


def isolate(data, members, old):
    symbol, cik, _ = LINKS[old]
    rows = data.loc[data.ticker.eq(symbol)].copy()
    dates = pd.to_datetime(rows.date)
    eligible = pd.Series(False, index=rows.index)
    for spell in members.loc[members.ticker.eq(old)].itertuples():
        start = max(pd.Timestamp("2010-01-01"), pd.Timestamp(spell.start))
        stop = min(pd.Timestamp("2020-01-01"), pd.Timestamp(spell.end)) if pd.notna(spell.end) else pd.Timestamp("2020-01-01")
        match = (dates >= start) & (dates < stop)
        if (match & eligible).any():
            raise ValueError(f"Overlapping spells for {old}")
        eligible |= match
    values = rows[["close", "adj_close", "volume"]]
    rows = rows.loc[eligible & (np.isfinite(values) & values.gt(0)).all(axis=1)].copy()
    rows["date"] = dates.loc[rows.index]
    if rows.date.duplicated().any():
        raise ValueError(f"Ambiguous price for {old}")
    return rows.assign(ticker=old, source_symbol=symbol, cik=cik).sort_values("date")


def review(rows, secondary):
    common = rows.merge(secondary, on=["ticker", "date"], suffixes=("", "_old"), validate="one_to_one")
    changes = common.sort_values("date")[["close", "close_old"]].pct_change(fill_method=None).dropna()
    rate = float((abs(changes.close - changes.close_old) <= .002).mean()) if len(changes) >= 100 else None
    return dict(overlap_changes=len(changes), agreement=rate, matched=rate is not None and rate >= .95)


def main():
    out = Path("data/phase3/quarantine/legacy")
    out.mkdir(parents=True, exist_ok=True)
    members = pd.read_csv("data/phase2/sp500_membership.csv")
    evidence = json.loads(Path("web/public/data/archive-coverage.json").read_text())
    with TemporaryDirectory() as tmp:
        raw = Path(tmp) / "archive.csv"
        if bounded(ARCHIVE, raw, 40_000_000) != evidence["sha256"]:
            raise ValueError("Unexpected secondary quote revision")
        peer = extract(raw.read_bytes(), members, set(LINKS))
    symbols = tuple(s for s, _, _ in LINKS.values())
    quotes = yf.download(list(symbols), start="2010-01-01", end="2020-01-01",
                         auto_adjust=False, actions=False, progress=False, timeout=25)
    data = reshape_yahoo_download(quotes, symbols)
    summary = {}
    for old, (symbol, cik, filing) in LINKS.items():
        rows = isolate(data, members, old)
        if rows.empty:
            summary[old] = dict(rows=0, matched=False, status="unavailable")
            continue
        payload = rows.to_csv(index=False).encode()
        digest = sha256(payload).hexdigest()
        (out / f"{old}-{digest}.csv").write_bytes(payload)
        summary[old] = dict(rows=len(rows), first=str(rows.date.min().date()), last=str(rows.date.max().date()),
                            provider=symbol, issuer=cik, filing=SEC+filing, sha256=digest,
                            **review(rows, peer))
    report = dict(admitted=False, secondary=evidence["sha256"], evidence=summary)
    (out / "review.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print("LEGACY_EVIDENCE", json.dumps(report, allow_nan=False))
    if not any(row["rows"] for row in summary.values()):
        raise ValueError("No price series returned")


if __name__ == "__main__":
    main()
