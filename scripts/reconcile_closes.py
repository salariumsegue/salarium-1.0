"""Verify recovered prices against subsequent daily closes, never mark accounts.

Run from the repo root. Freeze the first available comparison, including
discrepancies. On future runs only pending names need another vendor request.
The Dec 22 incident has separately sourced Nasdaq closes. Other days use
Yahoo daily prices from the same provider as the recovered pairs.
"""
from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
import json
from math import isfinite, prod
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf


def compare(bars, day, recovered):
    """Return None while pending, {} on match, or details on disagreement."""
    if not {"Close", "Stock Splits"} <= set(bars) or not bars.index.is_unique:
        return None
    at = pd.Timestamp(day)
    if at not in bars.index:
        return None
    price = bars.at[at, "Close"]
    if pd.isna(price) or not isfinite(price) or price <= 0:
        return None
    # Yahoo Close restates historic prices for subsequent stock splits.
    # A split on the signal date is already reflected in its recovered quote.
    later = bars.loc[bars.index > at, "Stock Splits"]
    if later.isna().any() or (later < 0).any():
        return None
    ratio = prod(float(x) for x in later if x != 0)
    original = float(price) * ratio
    if not isfinite(original) or original <= 0:
        return None
    if abs(original - recovered) <= 0.0001 + 1e-7 * recovered:
        return {}
    return dict(recovered=recovered, daily_close=float(price), subsequent_split_ratio=ratio,
                difference_on_original_basis=round(original - recovered, 8))


def reconcile(root, today, download=yf.download):
    report = root / "reconciliation.json"
    results = json.loads(report.read_text())["sessions"] if report.exists() else {}
    waiting = defaultdict(dict)
    sources = {p.stem: p for p in (root / "observations").glob("*.json")}
    if results.keys() - sources.keys():
        raise ValueError("Previously audited close source disappeared")
    for day, path in sorted(sources.items()):
        data = path.read_bytes()
        source = json.loads(data)
        if source["date"] != day or datetime.strptime(day, "%Y-%m-%d").date().isoformat() != day:
            raise ValueError(f"Invalid close source date {day}")
        if day > today.isoformat():
            raise ValueError(f"Future close {day}")
        closes = source["closes"]
        if not closes or not all(isfinite(x) and x > 0 for x in closes.values()):
            raise ValueError(f"Invalid recovered prices for {day}")
        digest = sha256(data).hexdigest()
        row = results.setdefault(day, dict(source_sha256=digest, matched=0,
                                           mismatches={}, pending=sorted(closes)))
        if row["source_sha256"] != digest:
            raise ValueError(f"Recovered evidence changed for {day}")
        reference = root / f"reference-{day}.json"
        if day == "2026-12-22" and reference.exists():
            data = reference.read_bytes()
            ref = json.loads(data)
            if ref["date"] != day or ref["provider"] != "Nasdaq":
                raise ValueError("Incorrect exchange reference")
            if row.setdefault("reference_sha256", sha256(data).hexdigest()) != sha256(data).hexdigest():
                raise ValueError("Exchange reference changed")
            for name in list(row["pending"]):
                if name not in ref["bars"]:
                    continue
                price = ref["bars"][name][3]
                if not isfinite(price) or price <= 0:
                    raise ValueError("Invalid exchange close")
                if abs(price - closes[name]) <= 0.0001 + 1e-7 * closes[name]:
                    row["matched"] += 1
                else:
                    row["mismatches"][name] = dict(recovered=closes[name], daily_close=price,
                                                    difference_on_original_basis=price-closes[name])
                row["pending"].remove(name)
                row.setdefault("nasdaq_checked", []).append(name)
                row["last_comparison"] = today.isoformat()
        for name in row["pending"]:
            waiting[name][day] = closes[name]

    names = sorted(waiting, key=lambda key: min(waiting[key]))
    for i in range(0, len(names), 50):
        batch = names[i:i+50]
        try:
            raw = download(tickers=batch, start=min(min(waiting[t]) for t in batch),
                           end=(today + timedelta(days=1)).isoformat(), interval="1d",
                           actions=True, auto_adjust=False, repair=False, keepna=True,
                           multi_level_index=True, group_by="ticker", ignore_tz=True,
                           progress=False, threads=4 if len(batch)>25 else False, timeout=10)
        except Exception as error:
            print(f"::warning::Daily close batch pending ({type(error).__name__})")
            continue
        if raw is None or raw.empty or not isinstance(raw.columns, pd.MultiIndex):
            continue
        for name in batch:
            if name not in raw.columns.get_level_values(0):
                continue
            bars = raw[name].dropna(how="all")
            for day, recovered in waiting[name].items():
                verdict = compare(bars, day, recovered)
                if verdict is None:
                    continue
                row = results[day]
                row["pending"].remove(name)
                if verdict:
                    row["mismatches"][name] = verdict
                else:
                    row["matched"] += 1
                row["last_comparison"] = today.isoformat()

    for day, row in results.items():
        pending, differences = len(row["pending"]), len(row["mismatches"])
        prefix = "::warning::" if differences or pending else ""
        print(f"{prefix}{day} daily close review: {row['matched']} matched, "
              f"{differences} mismatched, {pending} pending")
    if results:
        output = dict(method="Nasdaq daily close for nasdaq_checked. Otherwise Yahoo daily Close, split-normalized (same vendor).",
                      sessions=results)
        temp = report.with_suffix(".tmp")
        temp.write_text(json.dumps(output, sort_keys=True, indent=2, allow_nan=False) + "\n")
        temp.replace(report)
    return results


if __name__ == "__main__":
    reconcile(Path("close_audit"), datetime.now(ZoneInfo("America/New_York")).date())
