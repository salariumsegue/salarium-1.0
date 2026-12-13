"""Convert dated S&P 500 composition snapshots into membership intervals.

Input: the MIT-licensed "S&P 500 Historical Components & Changes (Updated).csv"
from github.com/fja05680/sp500 (columns date,tickers). Each row lists the
index members from that date until the next row. Output columns:
ticker,start,end where end is the first snapshot date without the ticker
(exclusive) and blank while the ticker is still listed in the last snapshot.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def intervals(rows):
    rows = sorted(rows)
    out, open_ = [], {}
    for day, members in rows:
        for t in members - open_.keys():
            open_[t] = day
        for t in [t for t in open_ if t not in members]:
            out.append((t, open_.pop(t), day))
    out += [(t, s, "") for t, s in open_.items()]
    return sorted(out, key=lambda r: (r[0], r[1]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path, default=Path("data/phase2/sp500_membership.csv"))
    p.add_argument("--source-commit", default="")
    a = p.parse_args()
    raw = a.source.read_bytes()
    rows = []
    for r in csv.DictReader(raw.decode().splitlines()):
        members = {t.strip() for t in r["tickers"].split(",") if t.strip()}
        rows.append((r["date"], members))
    spans = intervals(rows)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "start", "end"])
        w.writerows(spans)
    meta = dict(source="https://github.com/fja05680/sp500", license="MIT, Copyright (c) 2019-2020 Farrell J. Aultman",
                source_commit=a.source_commit, source_sha256=hashlib.sha256(raw).hexdigest(),
                first_snapshot=min(r[0] for r in rows), last_snapshot=max(r[0] for r in rows),
                snapshots=len(rows), intervals=len(spans), tickers=len({s[0] for s in spans}))
    a.output.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta)


if __name__ == "__main__":
    main()
