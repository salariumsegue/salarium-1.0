"""Fetch the new Phase 2 data families. Runs on GitHub Actions.

  insider   SEC Insider Transactions Data Sets (Forms 3/4/5), quarterly since 2010.
            Keeps non-derivative open-market purchases (P) and sales (S) for
            issuers in data/phase2/inputs/cik_map.csv. Dated by SEC filing date.
  text      10-K language change ("Lazy Prices"): for each 10-K of each issuer,
            cosine similarity of word counts with the issuer's previous 10-K and
            the change in length. Only statistics are stored, not the filings.
            --shard i --shards n splits issuers across parallel jobs.
  estimates Today's consensus EPS trend from Yahoo (current, 7/30/60/90 days ago).
            Free history is not available, so this builds a forward-only record.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
import time
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lab.sec_agent import user_agent  # noqa: E402

INSIDER_URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
DOC_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
WORD = re.compile(r"[a-z]{3,}")
TAG = re.compile(r"<[^>]+>")
ENTITY = re.compile(r"&#?\w+;")


class Sec:
    """Polite SEC client: declared agent, at most ~5 requests a second, backoff on 429/5xx."""

    def __init__(self, pause=0.7):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"})
        self.pause, self.last = pause, 0.0
        self.counts = Counter()

    def get(self, url, **kw):
        for attempt in range(5):
            wait = self.pause - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                r = self.s.get(url, timeout=60, **kw)
            except requests.RequestException:
                time.sleep(2 ** attempt)
                continue
            self.counts[r.status_code] += 1
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
            if r.status_code == 403:
                raise PermissionError(f"SEC 403 for {url}")
            time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"SEC unavailable after retries: {url}")


def quarters(start: str, today: date):
    y, q = int(start[:4]), 1
    while (y, q) <= (today.year, (today.month - 1) // 3 + 1):
        yield f"{y}q{q}"
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)


def _parse_date(v):
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(v.strip(), fmt).date().isoformat()
        except (ValueError, AttributeError):
            continue
    return ""


def cached_quarters(previous):
    """Recover exact source boundaries, including from the original cumulative logs.
    Filing dates alone cannot unambiguously identify the SEC distribution quarter.
    """
    meta = json.loads((previous / "manifest_insider.json").read_text())
    frame = pd.read_csv(previous / "insider.csv.gz", dtype=str, keep_default_na=False)
    counts = meta.get("quarter_rows")
    if counts is None:
        counts, pos = {}, 0
        log = (previous / "log_insider.txt").read_text()
        for q, n in re.findall(r"^insider (\d{4}q[1-4]): (\d+) rows so far", log, re.M):
            counts[q] = int(n) - pos
            pos = int(n)
    if (len(counts) != meta["quarters"] or sum(counts.values()) != len(frame)
            or meta["rows"] != len(frame) or list(counts) != sorted(counts)
            or any(n < 0 for n in counts.values())):
        raise ValueError("Cannot reconcile insider quarter boundaries")
    cached, pos = {}, 0
    for q, n in counts.items():
        cached[q] = frame.iloc[pos:pos + n]
        pos += n
    return cached, meta.get("next_review", 0)


def insider(out: Path, ciks: set[int], start: str, sec: Sec, previous=None) -> dict:
    cached, cursor = cached_quarters(previous) if previous else ({}, 0)
    # Retry all unpublished periods. Recheck the newest release and two archived
    # periods per run for data corrections and changes in issuer coverage.
    saved = sorted(cached)
    review = ({saved[-1], saved[cursor % len(saved)], saved[(cursor + 1) % len(saved)]}
              if saved else set())
    rows, counts, missing, reused = [], {}, [], 0
    for q in quarters(start, date.today()):
        if q in cached and q not in review:
            counts[q] = len(cached[q])
            rows.append(cached[q])
            reused += 1
            continue
        r = sec.get(INSIDER_URL.format(q=q))
        if r is None:
            if q in cached:
                raise ValueError(f"Previously published SEC quarter disappeared: {q}")
            missing.append(q)
            continue
        counts[q] = 0
        with ZipFile(io.BytesIO(r.content)) as z:
            def table(name):
                member = next(n for n in z.namelist() if n.upper().endswith(name))
                return pd.read_csv(z.open(member), sep="\t", dtype=str, quoting=csv.QUOTE_NONE,
                                   on_bad_lines="skip", low_memory=False)
            sub = table("SUBMISSION.TSV")
            sub = sub[pd.to_numeric(sub.ISSUERCIK, errors="coerce").isin(ciks)]
            if sub.empty:
                if q in cached and len(cached[q]):
                    raise ValueError(f"Missing issuers for {q}")
                continue
            trans = table("NONDERIV_TRANS.TSV")
            owners = table("REPORTINGOWNER.TSV")
        trans = trans[trans.TRANS_CODE.isin(["P", "S"])]
        rel = owners.groupby("ACCESSION_NUMBER").agg(
            owner=("RPTOWNERCIK", "first"),
            relationship=("RPTOWNER_RELATIONSHIP", lambda s: ";".join(sorted(set(s.dropna())))))
        m = trans.merge(sub[["ACCESSION_NUMBER", "FILING_DATE", "ISSUERCIK", "DOCUMENT_TYPE"]],
                        on="ACCESSION_NUMBER").merge(rel, left_on="ACCESSION_NUMBER", right_index=True, how="left")
        part = pd.DataFrame(dict(
            cik=pd.to_numeric(m.ISSUERCIK).astype(int), accession=m.ACCESSION_NUMBER,
            filed=m.FILING_DATE.map(_parse_date), traded=m.TRANS_DATE.map(_parse_date), code=m.TRANS_CODE,
            shares=pd.to_numeric(m.TRANS_SHARES, errors="coerce"),
            price=pd.to_numeric(m.TRANS_PRICEPERSHARE, errors="coerce"),
            owner=m.owner, relationship=m.relationship, form=m.DOCUMENT_TYPE))
        rows.append(part.dropna(subset=["shares"]))
        counts[q] = len(rows[-1])
        if q in cached and not counts[q] and len(cached[q]):
            raise ValueError(f"Missing transaction rows for {q}")
        print(f"insider {q}: {sum(len(x) for x in rows)} rows so far", flush=True)
    frame = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if frame.empty:
        raise ValueError("Empty insider update")
    frame.to_csv(out / "insider.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    return dict(quarters=len(counts), first=min(counts), last=max(counts),
                missing=missing, rows=len(frame), quarter_rows=counts,
                reused=reused, next_review=(cursor + 2) % len(counts))


def ten_ks(sec: Sec, cik: int, since: str):
    r = sec.get(SUBMISSIONS_URL.format(cik=cik))
    if r is None:
        return []
    data = r.json()
    blocks = [data["filings"]["recent"]]
    for f in data["filings"].get("files", []):
        page = sec.get(SUBMISSIONS_PAGE.format(name=f["name"]))
        if page is not None:
            blocks.append(page.json())
    out = []
    for b in blocks:
        for form, acc, filed, doc, period in zip(b["form"], b["accessionNumber"], b["filingDate"],
                                                 b["primaryDocument"], b["reportDate"]):
            if form in ("10-K", "10-K405", "10-KT") and filed >= since and doc:
                out.append(dict(form=form, accession=acc, filed=filed, doc=doc, period=period))
    return sorted(out, key=lambda x: x["filed"])


def words(html: str) -> Counter:
    text = ENTITY.sub(" ", TAG.sub(" ", html)).lower()
    return Counter(WORD.findall(text))


def cosine(a: Counter, b: Counter) -> float:
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else math.nan


def text(out: Path, ciks: list[int], since: str, shard: int, shards: int, sec: Sec, previous=None) -> dict:
    mine = [c for c in sorted(ciks) if c % shards == shard]
    path = f"filing_text_{shard}.csv"
    cache = {}
    if previous and (previous / path).exists():
        saved = pd.read_csv(previous / path, dtype=str, keep_default_na=False)
        manifest = json.loads((previous / f"manifest_text_{shard}.json").read_text())
        if len(saved) != manifest["rows"]:
            raise ValueError("Incomplete filing-language snapshot")
        cache = {(int(r["cik"]), r["accession"]): r for r in saved.to_dict("records")}
    rows, docs, reused = [], 0, 0
    for cik in mine:
        def fetch(filing):
            nonlocal docs
            response = sec.get(DOC_URL.format(cik=cik, acc=filing["accession"].replace("-", ""),
                                              doc=filing["doc"]))
            if response is None:
                raise ValueError(f"Unavailable filing {filing['accession']}")
            docs += 1
            return words(response.text)

        previous_row = previous_doc = previous_words = None
        filings = ten_ks(sec, cik, since)
        listed = {f["accession"] for f in filings}
        if any(k == cik and acc not in listed for k, acc in cache):
            raise ValueError(f"Lost filings for {cik}")
        for f in filings:
            saved = cache.get((cik, f["accession"]))
            predecessor = previous_row["accession"] if previous_row else ""
            if (saved and saved["prev_accession"] == predecessor
                    and saved["filed"] == f["filed"] and saved["period"] == f["period"]):
                rows.append(saved)
                previous_row, previous_doc, previous_words = saved, f, None
                reused += 1
                continue
            wc = fetch(f)
            n = sum(wc.values())
            if n < 2000:
                if saved:
                    raise ValueError(f"Truncated filing {f['accession']}")
                continue
            row = dict(cik=cik, accession=f["accession"], filed=f["filed"], period=f["period"], words=n,
                       similarity=math.nan, prev_words=math.nan, prev_accession=predecessor)
            if previous_row is not None:
                # Only a changed edge needs the preceding document. Never retain raw filings.
                if previous_words is None:
                    previous_words = fetch(previous_doc)
                    if sum(previous_words.values()) != int(previous_row["words"]):
                        raise ValueError("Cached predecessor does not match SEC filing")
                row.update(similarity=round(cosine(wc, previous_words), 6), prev_words=previous_row["words"])
            rows.append(row)
            previous_row, previous_doc, previous_words = row, f, wc
    if not rows:
        raise ValueError("Empty filing-language update")
    pd.DataFrame(rows).to_csv(out / path, index=False)
    return dict(issuers=len(mine), documents=docs, reused=reused, rows=len(rows))


def estimates(out: Path, tickers: list[str]) -> dict:
    import yfinance as yf
    from concurrent.futures import ThreadPoolExecutor

    today = date.today().isoformat()

    errors = []

    def one(t):
        rows = []
        try:
            tk = yf.Ticker(t.replace(".", "-"))
            for kind, table in (("trend", tk.eps_trend), ("revisions", tk.eps_revisions)):
                if table is None or table.empty:
                    continue
                for period, r in table.iterrows():
                    row = {"asof": today, "ticker": t, "kind": kind, "horizon": str(period)}
                    for k, v in r.items():
                        if str(k) in row:
                            continue
                        try:
                            row[str(k)] = None if pd.isna(v) else float(v)
                        except (TypeError, ValueError):
                            row[str(k)] = str(v)      # for example the currency code

                    rows.append(row)
        except Exception as exc:  # noqa: BLE001 - counted and the first few printed
            if len(errors) < 5:
                print(f"estimates {t}: {type(exc).__name__}: {exc}", flush=True)
            errors.append(t)
        return rows
    with ThreadPoolExecutor(6) as pool:
        rows = [r for chunk in pool.map(one, tickers) for r in chunk]
    folder = out / "estimates"
    folder.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("Empty consensus update")
    pd.DataFrame(rows).to_csv(folder / f"{today}.csv", index=False)
    return dict(date=today, tickers=len({r["ticker"] for r in rows}), requested=len(tickers), errors=len(errors))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("part", choices=["insider", "text", "estimates"])
    p.add_argument("--inputs", type=Path, default=Path("data/phase2/inputs"))
    p.add_argument("--output", type=Path, default=Path("data/phase2/alt"))
    p.add_argument("--previous", type=Path)
    p.add_argument("--since", default="2009-01-01")
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    cmap = pd.read_csv(a.inputs / "cik_map.csv", dtype=str, keep_default_na=False)
    mapped = cmap[cmap.cik != ""]
    ciks = sorted({int(c) for c in mapped.cik})
    sec = Sec()
    started = time.monotonic()
    if a.part == "insider":
        result = insider(a.output, set(ciks), a.since[:4], sec, a.previous)
    elif a.part == "text":
        result = text(a.output, ciks, a.since, a.shard, a.shards, sec, a.previous)
    else:
        members = pd.read_csv("data/phase2/sp500_membership.csv", keep_default_na=False)
        current = sorted(members.ticker[members.end == ""])
        result = estimates(a.output, current)
    result.update(part=a.part, seconds=round(time.monotonic() - started), http=dict(sec.counts),
                  finished=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    name = f"manifest_{a.part}" + (f"_{a.shard}" if a.part == "text" else "") + ".json"
    (a.output / name).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
