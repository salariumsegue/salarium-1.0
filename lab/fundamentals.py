"""Forward quality factor from same-filing annual SEC company facts.

Build the frozen seed once with python -m lab.fundamentals --seed-from
data/processed/sec_point_in_time_fundamental_facts.csv. Nightly invocation
without arguments updates a separate rolling cache when SEC_USER_AGENT is set.
"""
import argparse
import csv
from datetime import date, datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pandas as pd


SEED = Path("lab/sec_seed.json")
CACHE = Path("lab/sec_cache.json")
TAGS = ("Assets", "Liabilities", "NetIncomeLoss")
MAX_AGE = 550
BATCH = 25


def day(value):
    return date.fromisoformat(str(value)[:10])


def annual(rows):
    """Compact rows: fiscal end, filing date, accession, assets, liabilities, income."""
    filings = {}
    for row in rows:
        try:
            tag = row["concept"]
            if tag not in TAGS or row["form"] != "10-K" or row["fp"] != "FY":
                continue
            end, filed, accession = day(row["end"]), day(row["filed"]), row["accn"]
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
                continue
            if not 0 <= (filed - end).days <= 180:
                continue
            if tag == "NetIncomeLoss" and not 350 <= (end - day(row["start"])).days <= 379:
                continue
            amount = float(row["val"])
            if not math.isfinite(amount):
                continue
            key = (str(end), str(filed), accession)
            filings.setdefault(key, {}).setdefault(tag, set()).add(amount)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    for key, values in sorted(filings.items(), reverse=True):
        if all(len(values.get(tag, ())) == 1 for tag in TAGS):
            assets, liabilities, income = (next(iter(values[tag])) for tag in TAGS)
            if assets > 0 and liabilities >= 0:
                return [*key, assets, liabilities, income]
    return None


def facts(payload, cik):
    if int(payload["cik"]) != cik:
        raise ValueError("CIK mismatch")
    gaap = payload["facts"]["us-gaap"]
    return annual(dict(row, concept=tag) for tag in TAGS
                  for row in gaap.get(tag, {}).get("units", {}).get("USD", []))


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    tmp.replace(path)


def build_seed(path):
    issuers, rows = {}, {}
    with open(path, encoding="utf-8") as source:
        for row in csv.DictReader(source):
            symbol = row["requested_ticker"]
            cik = int(row["cik"])
            if issuers.setdefault(symbol, cik) != cik:
                raise ValueError("Ambiguous ticker mapping")
            if row["unit"] == "USD" and row["taxonomy"] == "us-gaap" and row["concept"] in TAGS:
                rows.setdefault(symbol, []).append(dict(row, fp=row["fiscal_period"],
                    accn=row["accession_number"], val=row["value"]))
    records = {t: annual(rows.get(t, [])) for t in issuers}
    write(SEED, {"issuers": issuers, "records": {t:r for t,r in records.items() if r}})


def load_cache():
    return json.loads(CACHE.read_text()) if CACHE.exists() else {}


def refresh(agent, today, fetch=urlopen, pause=time.sleep):
    """Refresh least recently attempted issuers first. Keep prior good facts on failure."""
    if not agent.strip():
        return {"status": "SEC_USER_AGENT absent, using saved filings", "updated": 0}
    issuers = json.loads(SEED.read_text())["issuers"]
    cache = load_cache()
    attempted = updated = 0
    blocked = False
    def checked(symbol):
        return cache.get(symbol, {}).get("attempt", "")
    for symbol in sorted(issuers, key=lambda t: (checked(t), t)):
        if attempted >= BATCH or checked(symbol) >= today:
            break
        cik = issuers[symbol]
        entry = cache.setdefault(symbol, {})
        if attempted:
            pause(.4)
        attempted += 1
        entry["attempt"] = today
        try:
            url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
            request = Request(url, headers={"User-Agent": agent})
            with fetch(request, timeout=12) as response:
                new = facts(json.load(response), cik)
            if new and new[1] <= today and new[:2] >= entry.get("row", [])[:2]:
                entry.update(row=new, cik=cik, retrieved=today)
                updated += 1
        except HTTPError as error:
            if error.code in (403, 429) or error.code >= 500:
                blocked = True
                break
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    if attempted:
        write(CACHE, cache)
    return {"status": "provider paused" if blocked else "batch complete",
            "attempted": attempted, "updated": updated}


def evidence(row, cik, as_of):
    end, filed, accession, assets, liabilities, income = row
    if not (day(end) <= day(filed) < as_of and (as_of - day(end)).days <= MAX_AGE):
        return None
    if not (assets > 0 and liabilities >= 0 and all(map(math.isfinite, (assets, liabilities, income)))):
        return None
    return dict(cik=cik, end=end, filed=filed, accession=accession,
                profitability=income/assets, leverage=liabilities/assets)


def quality(tickers, as_of):
    """Return only covered names. No imputation, and no same-day filings."""
    symbols = sorted(set(tickers))
    cutoff = day(as_of)
    rows = {}
    refreshed = 0
    try:
        seed = json.loads(SEED.read_text())
        cache = load_cache()
        for t in symbols:
            cik = seed["issuers"].get(t)
            if not cik:
                continue
            saved = seed["records"].get(t)
            item = cache.get(t, {})
            latest = item.get("row") if item.get("cik") == cik and item.get("retrieved", "") <= str(cutoff) else None
            for row in sorted(filter(None, (saved, latest)), reverse=True):
                datum = evidence(row, cik, cutoff)
                if datum:
                    rows[t] = datum
                    refreshed += int(row is latest)
                    break
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return dict(scores={}, evidence={}, coverage=0, eligible=len(symbols),
                    status="SEC evidence unavailable or malformed")
    scores = {}
    if len(rows) >= 2:
        frame = pd.DataFrame.from_dict(rows, orient="index")
        scores = (frame.profitability.rank(pct=True) - frame.leverage.rank(pct=True)).to_dict()
    status = f"Annual SEC filings, {refreshed} from newer cache" if rows else "No qualifying annual SEC filings"
    return dict(scores=scores, evidence=rows, coverage=len(rows), eligible=len(symbols), status=status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-from", type=Path)
    args = parser.parse_args()
    if args.seed_from:
        build_seed(args.seed_from)
    else:
        from lab.sec_agent import user_agent
        print(refresh(user_agent(), str(datetime.now(timezone.utc).date())))
