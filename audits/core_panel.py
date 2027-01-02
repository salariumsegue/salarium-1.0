"""Create a pre-return roster, then score only complete verified holding periods."""
import argparse
import csv
import json
import math
from pathlib import Path

import pandas as pd

from audits.core_selection import compare
from phase3.sectors import sector
from scripts.check_forward_record import advance, digest

START = "2026-12-11"
SIC = Path("data/phase3/core_sic.csv")


def extract(files, destination):
    """Input is the SEC financial statement data sets' sub.txt files."""
    ids = set(json.loads(Path("lab/sec_seed.json").read_text())["issuers"].values())
    tables = [pd.read_csv(f, sep="\t", usecols=["cik", "sic", "filed", "adsh"],
                          encoding="latin1") for f in files]
    data = pd.concat(tables, ignore_index=True).dropna()
    data = data[data.cik.isin(ids)].copy()
    data["filed"] = pd.to_datetime(data.filed.astype(str), format="%Y%m%d")
    data["sic"] = data.sic.astype(int)
    data = data.sort_values(["cik", "filed", "adsh"]).drop_duplicates()
    data[["cik", "filed", "adsh", "sic"]].to_csv(destination, index=False)


def roster(signal, ids, filings):
    date = signal["as_of"]
    industry, skipped, rows = {}, {}, []
    for rec in filings:
        if rec["filed"] >= date:
            continue
        cik = int(rec["cik"])
        prev = industry.get(cik)
        if not prev or rec["filed"] > prev["filed"]:
            industry[cik] = rec
        elif rec["filed"] == prev["filed"] and rec["sic"] != prev["sic"]:
            industry[cik] = dict(rec, sic=0)
    for ticker, core in sorted(signal["frozen"].items()):
        info = signal["scores"].get(ticker, {})
        key = ids.get(ticker)
        filing = industry.get(key)
        group = sector(int(filing["sic"])) if filing else None
        if "momentum" not in info:
            skipped[ticker] = "missing_momentum"
        elif not group:
            skipped[ticker] = "missing_sector" if key else "unmapped"
        elif core != info["core"] or not all(map(math.isfinite, [core, info["momentum"]])):
            raise ValueError("Invalid archived score")
        else:
            rows.append(dict(signal_date=date, ticker=ticker, core_score=core,
                             momentum=info["momentum"], sector=group, cik=key,
                             accession=filing["adsh"], filed=filing["filed"]))
    return dict(date=date, frozen=len(signal["frozen"]), excluded=skipped, rows=rows)


def freeze():
    ids = json.loads(Path("lab/sec_seed.json").read_text())["issuers"]
    with SIC.open() as f:
        labels = list(csv.DictReader(f))
    days = {}
    for path in sorted(Path("research_ledger/signals").glob("*.json")):
        signal = json.loads(path.read_text())
        if signal["as_of"] != path.stem:
            raise ValueError("Changed signal date")
        days[path.stem] = dict(roster(signal, ids, labels), source=digest(path))
    periods = []
    day = START
    while day <= max(days):
        if day not in days:
            raise ValueError(f"Missing scheduled signal {day}")
        periods.append(dict(signal_date=day, entry_date=advance(day, 1), exit_date=advance(day, 11)))
        day = advance(day, 10)
    return dict(sic=digest(SIC), days=days, periods=periods)


def export(frozen, data, through):
    """One verified total return per (entry, exit, ticker), including BIL."""
    periods = [p for p in frozen["periods"] if p["exit_date"] <= through]
    if not periods:
        raise ValueError("No mature interval")
    keys = ["entry_date", "exit_date", "ticker"]
    if data.duplicated(keys).any() or not data.verified.eq(True).all() or data.vintage.nunique(dropna=False) != 1:
        raise ValueError("Duplicate, unverified or mixed vintage")
    if data.vintage.isna().any() or data.source.fillna("").eq("").any():
        raise ValueError("Missing provenance")
    rates = data.set_index(keys).total_return.to_dict()
    rows = []
    for p in periods:
        date = p["signal_date"]
        if p["entry_date"] != advance(date, 1) or p["exit_date"] != advance(date, 11):
            raise ValueError("Wrong trading calendar")
        holding = frozen["days"][date]["rows"]
        if len(holding) < 10:
            raise ValueError("Insufficient roster")
        def get(ticker):
            value = rates.get((p["entry_date"], p["exit_date"], ticker))
            if value is None or not math.isfinite(value) or value <= -1:
                raise ValueError(f"Missing or invalid verified return for {ticker} on {date}")
            return value
        cash = get("BIL")
        rows.extend(dict(row, **{k: p[k] for k in keys[:2]},
                         cash_return=cash, total_return=get(row["ticker"])) for row in holding)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sub", nargs="+")
    cli.add_argument("--roster", type=Path, required=True)
    cli.add_argument("--returns", type=Path)
    cli.add_argument("--through")
    cli.add_argument("--panel", type=Path)
    a = cli.parse_args()
    if a.returns:
        if not a.panel or not a.through or a.sub:
            cli.error("Pass --through and --panel with a previously frozen roster")
        fixed = json.loads(a.roster.read_text())
        current = freeze()
        if (any(current["days"].get(k) != v for k, v in fixed["days"].items())
                or current["periods"][:len(fixed["periods"])] != fixed["periods"]):
            raise ValueError("Roster differs from archived evidence")
        frame = export(fixed, pd.read_csv(a.returns), a.through)
        print(json.dumps(compare(frame)))
        frame.to_csv(a.panel, index=False, mode="x")
    else:
        if a.sub:
            extract(a.sub, SIC)
        fixed = freeze()
        with a.roster.open("x") as out:
            json.dump(fixed, out, sort_keys=True, allow_nan=False)
        for d, r in fixed["days"].items():
            print(d, r["frozen"], len(r["rows"]), ",".join(r["excluded"]))
        print(fixed["periods"])
