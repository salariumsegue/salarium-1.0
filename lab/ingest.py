"""One official SEC bulk request per New York day. No per-company fanout."""
import json
import math
import os
import tempfile
from datetime import datetime
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo

from lab.fundamentals import CACHE, SEED, annual, day, write

URL = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
REPORT = Path("web/public/data/ingestion.json")
FIELDS = {
    "cfo": ("NetCashProvidedByUsedInOperatingActivities",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"),
    "operating_income": ("OperatingIncomeLoss",),
}


def reports(payload, cik, today):
    if int(payload["cik"]) != cik:
        raise ValueError("Issuer mismatch")
    gaap = payload["facts"].get("us-gaap", {})
    tags = {"Assets", "Liabilities", "NetIncomeLoss"}.union(*FIELDS.values())
    groups = {}
    for tag in tags:
        for row in gaap.get(tag, {}).get("units", {}).get("USD", []):
            if row.get("form") != "10-K" or row.get("fp") != "FY":
                continue
            try:
                if row["filed"] > today or (day(today)-day(row["end"])).days > 3650:
                    continue
                if tag not in ("Assets","Liabilities") and not 350 <= (day(row["end"])-day(row["start"])).days <= 379:
                    continue
                if math.isfinite(float(row["val"])):
                    groups.setdefault((row["end"],row["filed"],row["accn"]), []).append(dict(row, concept=tag))
            except (KeyError, ValueError, TypeError, OverflowError):
                continue
    result = []
    for key in sorted(groups):
        rows = groups[key]
        base = annual(rows)
        if not base:
            continue
        fields = {}
        for name, aliases in FIELDS.items():
            fields[name] = None
            for tag in aliases:
                values = {float(r["val"]) for r in rows if r["concept"]==tag}
                if values:
                    if len(values)==1:
                        fields[name] = values.pop()
                    break
        result.append(dict(end=base[0], filed=base[1], accession=base[2],
                           assets=base[3], liabilities=base[4], income=base[5], **fields))
    return result


def ingest(path, today, issuers, previous):
    cache = previous.copy()
    matched = updated = 0
    with ZipFile(path) as archive:
        files = {Path(i.filename).name:i for i in archive.infolist()}
        for symbol,cik in issuers.items():
            info = files.get(f"CIK{cik:010d}.json")
            if info is None or info.file_size > 160*1024**2:
                continue
            matched += 1
            rows = reports(json.loads(archive.read(info)), cik, today)
            if not rows:
                continue
            latest = rows[-1]
            base = [latest[k] for k in ("end","filed","accession","assets","liabilities","income")]
            old = cache.get(symbol, {})
            if old.get("cik",cik) != cik or old.get("row",[])[:2] > base[:2]:
                continue
            retrieved = old.get("retrieved", today) if old.get("row")==base else today
            cache[symbol] = dict(attempt=today,cik=cik,retrieved=retrieved,row=base,annual=rows)
            updated += 1
    if matched < .8*len(issuers) or updated < .4*len(issuers):
        raise ValueError("Archive coverage below minimum")
    return cache,matched,updated


def download(path,agent,fetch):
    started = monotonic()
    with fetch(Request(URL,headers={"User-Agent":agent}),timeout=45) as stream, path.open("wb") as out:
        if stream.status != 200:
            raise ValueError("Incomplete response")
        while chunk := stream.read(2**20):
            if not out.tell() and not chunk.startswith(b"PK"):
                raise ValueError("Response was not ZIP")
            out.write(chunk)
            if out.tell()>6*1024**3 or monotonic()-started>380:
                raise ValueError("Archive exceeds transfer budget")


def refresh(today,agent,archive=None,fetch=urlopen):
    if not archive and REPORT.exists() and json.loads(REPORT.read_text()).get("date")==today:
        return json.loads(REPORT.read_text())
    issuers = json.loads(SEED.read_text())["issuers"]
    previous = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    report = dict(date=today,status="offline",http=None,matched=0,updated=0,latest_filing=None,
                  source="SEC Company Facts nightly archive",detail="SEC_USER_AGENT missing")
    try:
        if archive or agent.strip():
            with tempfile.TemporaryDirectory() as temp:
                path = Path(archive) if archive else Path(temp)/"facts.zip"
                if not archive:
                    download(path,agent,fetch)
                    report["http"] = 200
                cache,matched,updated = ingest(path,today,issuers,previous)
                write(CACHE,cache)
                previous = cache
                report.update(status="updated",matched=matched,updated=updated,
                              detail="Local SEC archive" if archive else "Verified issuer and filing matches")
    except HTTPError as e:
        report.update(status="paused", http=e.code,detail=f"SEC HTTP {e.code}, retained previous filings")
    except (OSError, ValueError, KeyError, BadZipFile, TypeError) as e:
        report.update(status="failed",detail=f"{type(e).__name__}, retained previous filings")
    report["latest_filing"] = max((v["row"][1] for v in previous.values() if v.get("row")),default=None)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    write(REPORT,report)
    return report


if __name__=="__main__":
    today = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    result = refresh(today,os.getenv("SEC_USER_AGENT",""),os.getenv("SEC_ARCHIVE"))
    print(json.dumps(result))
    if result["status"]!="updated":
        print("::warning::"+result["detail"])
