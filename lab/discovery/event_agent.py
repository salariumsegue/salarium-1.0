"""Independent Form 8-K proposal pilot. No market data, trial or account access.

CIK sampling tests extraction only. Current ticker links do not establish historical
identity. Missing pages, unknown item codes and unsampled issuers are never controls.
"""
import argparse
import csv
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

START, END = "2012-01-01", "2019-12-31"
# Each item group earns at most one specification. Define the prior before sampling.
MECHANISMS = {
    "reliability": (-1, "Investors may understate the cost of replacing unreliable financial information."),
    "impairment": (-1, "An impairment may reveal persistent excess capacity before forecasts adjust."),
    "restructuring": (1, "Exit plans may restore operating margins as fixed costs fall."),
}
ITEMS = {"2.05", "2.06", "4.02"}


def classify(codes):
    if "4.02" in codes:
        return "reliability"
    # Do not mistake co-announced write-downs for standalone exit plans.
    if {"2.05", "2.06"} <= codes:
        return "mixed"
    if "2.06" in codes:
        return "impairment"
    if "2.05" in codes:
        return "restructuring"


class Metadata:
    """Read only EDGAR submissions metadata, with a single hard request and wire budget."""
    def __init__(self, agent, budget=24 * 1024**2, calls=120):
        self.agent, self.remaining, self.calls = agent, budget, calls

    def __call__(self, name):
        if self.remaining <= 0 or self.calls <= 0:
            raise ValueError("metadata budget exhausted")
        time.sleep(.3)
        self.calls -= 1
        req = Request("https://data.sec.gov/submissions/" + name,
                      headers={"User-Agent": self.agent, "Accept-Encoding": "gzip"})
        with urlopen(req, timeout=25) as res:
            data = res.read(self.remaining)
            self.remaining -= len(data)
            if self.remaining == 0:
                raise ValueError("metadata budget reached")
            if res.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
        return json.loads(data)


def events(cik, fetch):
    prefix = f"CIK{cik:010d}"
    obj = fetch(prefix + ".json")
    if int(obj["cik"]) != cik:
        raise ValueError("issuer mismatch")
    filings = obj["filings"]
    blocks = [filings["recent"]]
    for entry in filings["files"]:
        if entry["filingTo"] < START or entry["filingFrom"] > END:
            continue
        if not re.fullmatch(prefix + r"-submissions-\d+\.json", entry["name"]):
            raise ValueError("unexpected archive")
        block = fetch(entry["name"])
        if len(block["form"]) != int(entry["filingCount"]):
            raise ValueError("incomplete archive")
        blocks.append(block)
    seen, rows = {}, []
    for b in blocks:
        for form, filed, acc, items in zip(b["form"], b["filingDate"], b["accessionNumber"],
                                          b["items"], strict=True):
            if form != "8-K" or not START <= filed <= END:
                continue
            date.fromisoformat(filed)
            codes = {x.strip() for x in items.split(",") if x.strip()} if isinstance(items, str) else set()
            if not acc or not codes or any(not re.fullmatch(r"\d+\.\d\d", x) for x in codes):
                raise ValueError("missing or ambiguous 8-K metadata")
            if acc in seen:
                if seen[acc] != (filed, codes):
                    raise ValueError("conflicting accession")
                continue
            seen[acc] = (filed, codes)
            if codes & ITEMS:
                rows.append(dict(cik=cik, filed=filed, accession=acc, items=sorted(codes),
                                 mechanism=classify(codes)))
    return sorted(rows, key=lambda r: (r["filed"], r["accession"])), len(seen)


def propose(ciks, fetch):
    rows, deferred, inspected = [], {}, {}
    for cik in ciks:
        try:
            found, n = events(cik, fetch)
        except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
            deferred[str(cik)] = type(exc).__name__
            continue
        if not n:
            deferred[str(cik)] = "no original 8-K observed"
            continue
        inspected[str(cik)] = n
        rows.extend(found)
    proposals = []
    for key, (sign, thesis) in MECHANISMS.items():
        group = [r for r in rows if r["mechanism"] == key]
        if group:
            proposals.append(dict(mechanism=key, direction=sign, thesis=thesis,
                                  filings=len(group), issuers=len({r["cik"] for r in group})))
    return dict(source="SEC EDGAR Form 8-K item metadata", window=[START, END],
                status="proposal only", inspected=inspected, deferred=deferred,
                design="First trading close strictly after filing date. Compare 20-session returns "
                       "to sector and size peers. Require dated issuer links, complete archives "
                       "and a separately registered event study. No inference from pilot frequencies.",
                proposals=proposals, events=rows)


def main():
    from lab.sec_agent import user_agent

    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--issuers", type=Path, required=True)
    arg.add_argument("--limit", type=int, default=24, choices=range(1, 65))
    arg.add_argument("--out", type=Path, required=True)
    args = arg.parse_args()
    with args.issuers.open() as stream:
        ciks = {int(r["cik"]) for r in csv.DictReader(stream) if r["cik"]}
    # Stable, independent of current prices, returns, issuer size and CIK assignment order.
    sample = sorted(ciks, key=lambda c: hashlib.sha256(str(c).encode()).digest())[:args.limit]
    result = propose(sample, Metadata(user_agent()))
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2)
    print("FORM_8K_PILOT", len(result["inspected"]), "inspected", len(result["deferred"]),
          "deferred", json.dumps(result["proposals"]))


if __name__ == "__main__":
    main()
