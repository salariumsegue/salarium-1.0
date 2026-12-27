"""Fetch the Phase 2 research inputs: SEC company facts and adjusted prices.

By default refresh only changed issuers plus one rotating reconciliation bucket.
Use --bulk explicitly to bootstrap from the official nightly archive.
Covers every ticker that was an S&P 500 member on or after --since, plus SPY.

Outputs under data/phase2/inputs/:
  sec_facts.csv.gz     one row per reported fact (10-K/10-Q and amendments)
  cik_map.csv          ticker -> CIK with how the mapping was made
  prices.csv.gz        date,ticker,close,adj_close,volume
  splits.csv           date,ticker,ratio from Yahoo split history
  manifest.json        counts, timings, HTTP status, coverage gaps
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
import gzip
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FACTS_URL = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT"}
TAGS = {
    "us-gaap": [
        "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
        "GrossProfit", "OperatingIncomeLoss", "NetIncomeLoss",
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "Assets", "Liabilities", "StockholdersEquity", "AssetsCurrent", "LiabilitiesCurrent",
        "CashAndCashEquivalentsAtCarryingValue", "LongTermDebtNoncurrent", "LongTermDebt",
        "ResearchAndDevelopmentExpense", "DepreciationDepletionAndAmortization",
        "PaymentsForRepurchaseOfCommonStock", "PaymentsOfDividends",
        "EarningsPerShareDiluted", "CommonStockSharesOutstanding",
        "WeightedAverageNumberOfDilutedSharesOutstanding",
    ],
    "dei": ["EntityCommonStockSharesOutstanding"],
}
FIELDS = ["cik", "taxonomy", "tag", "unit", "start", "end", "val", "filed", "form", "fp", "fy", "accn"]


def yahoo_symbol(t: str) -> str:
    return t.replace(".", "-")


def sec_key(t: str) -> str:
    return t.upper().replace(".", "-").replace("/", "-")


def universe(membership: Path, since: str) -> list[str]:
    m = pd.read_csv(membership, keep_default_na=False)
    live = m[(m.end == "") | (m.end >= since)]
    return sorted(set(live.ticker))


def cik_map(session: requests.Session, tickers: list[str]) -> pd.DataFrame:
    response = session.get(TICKERS_URL, timeout=60)
    response.raise_for_status()
    table = {sec_key(v["ticker"]): (int(v["cik_str"]), v["title"]) for v in response.json().values()}
    rows = []
    for t in tickers:
        hit = table.get(sec_key(t))
        rows.append(dict(ticker=t, cik=hit[0] if hit else "", title=hit[1] if hit else "",
                         method="sec-current-ticker" if hit else "unmapped"))
    return pd.DataFrame(rows)


def download(session: requests.Session, path: Path, budget_seconds: int = 900) -> dict:
    started = time.monotonic()
    with session.get(FACTS_URL, stream=True, timeout=60) as response:
        status = response.status_code
        response.raise_for_status()
        size = 0
        digest = hashlib.sha256()
        with path.open("wb") as out:
            for chunk in response.iter_content(2**20):
                if size == 0 and not chunk.startswith(b"PK"):
                    raise ValueError("SEC response was not a ZIP archive")
                out.write(chunk)
                digest.update(chunk)
                size += len(chunk)
                if time.monotonic() - started > budget_seconds:
                    raise TimeoutError("SEC archive exceeded transfer budget")
    return dict(http=status, bytes=size, seconds=round(time.monotonic() - started, 1),
                sha256=digest.hexdigest(), last_modified=response.headers.get("Last-Modified"))


def write_issuer(writer, cik, payload):
    if int(payload["cik"]) != cik or not payload.get("facts"):
        raise ValueError(f"Missing or mismatched company facts for {cik}")
    rows = 0
    seen = set()
    for taxonomy, tags in TAGS.items():
        facts = payload.get("facts", {}).get(taxonomy, {})
        for tag in tags:
            for unit, items in facts.get(tag, {}).get("units", {}).items():
                for r in items:
                    if r.get("form") not in FORMS:
                        continue
                    key = (tag, unit, r.get("start"), r.get("end"), r.get("val"), r.get("accn"))
                    if key in seen:
                        continue
                    seen.add(key)
                    writer.writerow([cik, taxonomy, tag, unit, r.get("start", ""), r.get("end"),
                                     r.get("val"), r.get("filed"), r.get("form"), r.get("fp", ""),
                                     r.get("fy", ""), r.get("accn")])
                    rows += 1
    return rows


def extract(zip_path: Path, ciks: set[int], out_path: Path) -> dict:
    found = rows = 0
    names = {}
    with ZipFile(zip_path) as archive, gzip.open(out_path, "wt", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        index = {Path(i.filename).name: i for i in archive.infolist()}
        for cik in sorted(ciks):
            info = index.get(f"CIK{cik:010d}.json")
            if info is None:
                continue
            payload = json.loads(archive.read(info))
            if int(payload.get("cik", -1)) != cik:
                raise ValueError(f"Issuer mismatch inside archive for CIK {cik}")
            found += 1
            names[cik] = payload.get("entityName", "")
            rows += write_issuer(writer, cik, payload)
    return dict(companies_found=found, fact_rows=rows, entity_names=names)


class IssuerUpdates:
    """Count compressed bytes from the HTTP stream, cap traffic and pace requests."""

    def __init__(self, session, limit=640 * 1024**2):
        self.session, self.limit, self.size, self.calls = session, limit, 0, 0

    def fetch(self, kind, cik):
        url = f"https://data.sec.gov/{kind}/CIK{cik:010d}.json"
        for attempt in range(3):
            time.sleep(.25 if not attempt else 2 ** attempt)
            self.calls += 1
            try:
                with self.session.get(url, timeout=45, stream=True) as response:
                    if response.status_code in (429, 500, 502, 503, 504):
                        continue
                    response.raise_for_status()
                    try:
                        item = response.json()
                    finally:
                        self.size += response.raw.tell()
                        if self.size > self.limit:
                            raise ValueError("SEC request budget exceeded. Retaining prior snapshot.")
                    if int(item["cik"]) != cik:
                        raise ValueError(f"Unexpected SEC identifier for {cik}")
                    return item
            except requests.HTTPError:
                raise
            except requests.RequestException:
                if attempt == 2:
                    raise
        raise RuntimeError(f"Could not verify {kind} for {cik}")


def update_facts(client, previous, out_path, ciks, now):
    """Replace complete issuer histories. Filing dates, amendments and zeros survive unchanged."""
    meta = json.loads((previous / "manifest.json").read_text())
    if meta["sec_status"] != "updated" or not meta["sec_extract"]["fact_rows"]:
        raise ValueError("A successful snapshot is required")
    cutoff = datetime.fromisoformat(meta["generated"])
    if cutoff > now:
        raise ValueError("Future snapshot")
    # Capture late XBRL publication. A long outage forces issuer-by-issuer reconciliation.
    since = (cutoff - timedelta(days=10)).date().isoformat()
    old = pd.read_csv(previous / "cik_map.csv", keep_default_na=False, dtype=str)
    names = {int(c): n for c, n in zip(old.cik, old.entity) if c and n and int(c) in ciks}
    bucket = int(meta.get("sec_download", {}).get("next_bucket", 0))
    refresh = set()
    for cik in sorted(ciks):
        if cik not in names or cik % 13 == bucket or (now - cutoff).days > 60:
            refresh.add(cik)
            continue
        recent = client.fetch("submissions", cik)["filings"]["recent"]
        filings = list(zip(recent["form"], recent["filingDate"], strict=True))
        if not filings or min(d for _, d in filings) >= since or any(
            f in FORMS and d >= since for f, d in filings
        ):
            refresh.add(cik)

    staged = out_path.with_suffix(".part")
    seen, copied, updated = 0, 0, 0
    old_counts = Counter()
    with gzip.open(previous / "sec_facts.csv.gz", "rt", newline="") as src, \
            gzip.open(staged, "wt", newline="") as dst:
        reader, writer = csv.reader(src), csv.writer(dst)
        if next(reader) != FIELDS:
            raise ValueError("Changed facts schema")
        writer.writerow(FIELDS)
        for row in reader:
            seen += 1
            cik = int(row[0])
            old_counts[cik] += 1
            if cik in ciks and cik not in refresh:
                writer.writerow(row)
                copied += 1
        if seen != meta["sec_extract"]["fact_rows"]:
            raise ValueError("Incomplete prior snapshot")
        for cik in sorted(refresh):
            payload = client.fetch("api/xbrl/companyfacts", cik)
            rows = write_issuer(writer, cik, payload)
            if not rows and old_counts[cik]:
                raise ValueError(f"Lost all historical facts for {cik}")
            updated += rows
            names[cik] = payload.get("entityName", "")
    if not copied + updated:
        raise ValueError("No usable facts")
    staged.replace(out_path)
    transfer = dict(mode="incremental", http=200, bytes=client.size, calls=client.calls,
                    last_modified=None, issuers_refreshed=len(refresh), next_bucket=(bucket+1) % 13)
    return transfer, dict(companies_found=len(names), fact_rows=copied+updated, entity_names=names)


def prices(tickers: list[str], start: str, batch: int = 80) -> tuple[pd.DataFrame, list[str]]:
    import yfinance as yf
    from src.data_sources.yahoo_market_data import drop_unusable_yahoo_rows, reshape_yahoo_download

    symbols = {yahoo_symbol(t): t for t in tickers}
    frames = []
    keys = sorted(symbols)
    for i in range(0, len(keys), batch):
        chunk = keys[i:i + batch]
        for attempt in range(3):
            try:
                raw = yf.download(tickers=chunk, start=start, auto_adjust=False, actions=False,
                                  progress=False, threads=True, group_by="column")
                frame = drop_unusable_yahoo_rows(reshape_yahoo_download(raw=raw, requested_tickers=tuple(chunk)))
                frames.append(frame[["date", "ticker", "close", "adj_close", "volume"]])
                break
            except Exception as exc:  # noqa: BLE001 - retried and reported
                print(f"Yahoo batch {i} attempt {attempt + 1}: {exc}", flush=True)
                time.sleep(5)
        print(f"prices {min(i + batch, len(keys))}/{len(keys)}", flush=True)
    data = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["date", "ticker", "close", "adj_close", "volume"])
    data["ticker"] = data["ticker"].map(lambda s: symbols.get(s, s))
    data = data.dropna(subset=["adj_close"]).drop_duplicates(["date", "ticker"])
    missing = sorted(set(tickers) - set(data.ticker))
    return data, missing


def splits(tickers: list[str]) -> pd.DataFrame:
    """Split history, so filed share counts can be matched to split-adjusted closes."""
    import yfinance as yf
    from concurrent.futures import ThreadPoolExecutor

    def one(t):
        for attempt in range(3):
            try:
                s = yf.Ticker(yahoo_symbol(t)).splits
                return [(str(d)[:10], t, float(r)) for d, r in s.items() if r and r > 0]
            except Exception:  # noqa: BLE001 - retried, then treated as no splits
                time.sleep(2 + attempt)
        return []
    with ThreadPoolExecutor(8) as pool:
        rows = [r for chunk in pool.map(one, tickers) for r in chunk]
    return pd.DataFrame(rows, columns=["date", "ticker", "ratio"]).sort_values(["ticker", "date"])


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--membership", type=Path, default=Path("data/phase2/sp500_membership.csv"))
    p.add_argument("--since", default="2010-01-01")
    p.add_argument("--price-start", default="2009-01-01")
    p.add_argument("--output", type=Path, default=Path("data/phase2/inputs"))
    p.add_argument("--previous", type=Path, default=Path("data/phase2/previous"))
    p.add_argument("--bulk", action="store_true", help="Explicitly bootstrap using the large Company Facts archive")
    p.add_argument("--skip-prices", action="store_true")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    if a.previous.resolve() == a.output.resolve():
        p.error("Use a separate staging directory")
    from lab.sec_agent import user_agent
    agent = user_agent()
    session = requests.Session()
    session.headers.update({"User-Agent": agent, "Accept-Encoding": "gzip, deflate"})
    tickers = universe(a.membership, a.since)
    manifest: dict = dict(generated=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          membership_since=a.since, tickers=len(tickers))

    mapping = cik_map(session, tickers)
    mapping.to_csv(a.output / "cik_map.csv", index=False)
    mapped = {int(c) for c in mapping.cik if c != ""}
    manifest["cik_mapped"] = len(mapped)
    manifest["cik_unmapped"] = sorted(mapping.loc[mapping.cik == "", "ticker"])

    try:
        if a.bulk:
            with tempfile.TemporaryDirectory() as tmp:
                zip_path = Path(tmp) / "companyfacts.zip"
                manifest["sec_download"] = dict(download(session, zip_path), mode="bulk")
                stats = extract(zip_path, mapped, a.output / "sec_facts.csv.gz")
        else:
            manifest["sec_download"], stats = update_facts(
                IssuerUpdates(session), a.previous, a.output / "sec_facts.csv.gz", mapped,
                datetime.fromisoformat(manifest["generated"]))
        if not stats["fact_rows"] or not stats["companies_found"]:
            raise ValueError("Empty SEC snapshot")
        names = stats.pop("entity_names")
        mapping["entity"] = mapping.cik.map(lambda c: names.get(int(c), "") if c != "" else "")
        mapping.to_csv(a.output / "cik_map.csv", index=False)
        manifest["sec_extract"] = stats
        manifest["sec_status"] = "updated"
    except Exception as exc:  # noqa: BLE001 - recorded and surfaced
        manifest["sec_status"] = f"failed: {type(exc).__name__}: {exc}"
        print("::error::SEC refresh failed", exc, flush=True)
        (a.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        return 1

    if not a.skip_prices:
        frame, missing = prices(tickers + ["SPY"], a.price_start)
        if frame.empty or "SPY" not in set(frame.ticker):
            raise ValueError("Incomplete price refresh")
        if not a.bulk:
            prior = json.loads((a.previous / "manifest.json").read_text())
            if (str(frame.date.max())[:10] < prior["prices"]["last"]
                    or frame.ticker.nunique() < .95 * prior["prices"]["tickers"]
                    or len(mapped) < .95 * prior["cik_mapped"]):
                raise ValueError("Stale prices or material coverage loss")
        frame.to_csv(a.output / "prices.csv.gz", index=False, float_format="%.6g",
                     compression={"method": "gzip", "mtime": 0})
        events = splits(sorted(set(frame.ticker)))
        events.to_csv(a.output / "splits.csv", index=False)
        manifest["splits"] = len(events)
        manifest["prices"] = dict(rows=len(frame), tickers=int(frame.ticker.nunique()),
                                  first=str(frame.date.min())[:10], last=str(frame.date.max())[:10],
                                  missing=missing)
    (a.output / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("cik_unmapped",)}, default=str)[:4000])
    return 0 if manifest.get("sec_status") == "updated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
