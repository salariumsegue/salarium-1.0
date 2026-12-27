"""Reconcile provider omissions with dated in-index gaps using metadata only.

Read summaries, never quote panels, forecasts, or held-out returns. Nothing here
authorizes admission. A cash payment is evidence about the terminal event only.
"""
import argparse
import csv
import json
from collections import Counter
from datetime import date
from pathlib import Path

# Ordinary-share consideration at completion, excluding dissenters and affiliates.
# Never add these dollar amounts to adjusted prices. Same-day archive records may
# already include consideration, and an index deletion can lag actual trading.
SEC = "https://www.sec.gov/Archives/edgar/data/"
CASH = {
    "CSRA": ("2018-04-03", 41.25, SEC + "1646383/000119312518106369/d562306d8k.htm"),
    "HAR": ("2017-03-10", 112, SEC + "800459/000119312517078968/d184457dex991.htm"),
    "WFM": ("2017-08-28", 42, SEC + "1018724/000119312517269093/d448689d8k.htm"),
    "RHT": ("2019-07-09", 190, SEC + "1087423/000095014219001517/eh1900896_8ka1-rh.htm"),
}
# Stock and a contingent value right accompany the cash. Block cash-only treatment.
MIXED = {"CELG": SEC + "14272/000114036119021048/form8k.htm"}


def reconcile(manifest, intelligence, archive, members):
    """Sort review work by evidence, then affected development history, never returns."""
    prices = manifest["prices"]
    symbols = {r["ticker"] for r in members if not r["end"] or r["end"] >= manifest["membership_since"]}
    missing = set(prices["missing"])
    if ("SPY" in symbols or not missing <= symbols or len(missing) != len(prices["missing"])
            or len(symbols) != manifest["tickers"] or prices["tickers"] != len(symbols - missing) + 1):
        raise ValueError("Expected distinct member tickers plus one priced benchmark")
    prior = intelligence["recovery"]
    unresolved, recovered = set(prior["unresolved"]), set(prior["symbols"])
    if (prior["through"] != "2019-12-31" or unresolved & recovered
            or len(unresolved) != prior["missing"] or not unresolved | recovered <= symbols):
        raise ValueError("Incompatible development coverage report")
    events = {**archive["events"], **CASH}
    checked = set(archive["checked"])
    rows = []
    for ticker in sorted(unresolved | missing):
        info = archive["details"].get(ticker, {})
        if info and not "2010-01-01" <= info["last"] <= prior["through"]:
            raise ValueError("Out-of-period archive evidence")
        valid = (ticker in checked and info.get("overlap", 0) >= 100
                 and (info.get("agreement") or 0) >= .95)
        event = events.get(ticker)
        if ticker in MIXED:
            event = None
        if ticker in recovered:
            task = "recheck_previous_alias"
        elif ticker not in unresolved:
            task = "outside_previous_gap_list"
        elif ticker in MIXED:
            task = "resolve_non_cash_consideration"
        elif event and valid:
            task = "verify_terminal_basis"
        elif event:
            task = "cross_check_cash_exit_history"
        elif valid:
            task = "verify_issuer_and_exit"
        elif info:
            task = "cross_check_history"
        else:
            task = "source_history"
        row = dict(ticker=ticker, provider_missing=ticker in missing, task=task,
                   previous_gap=ticker in unresolved, checked=valid,
                   archived_rows=info.get("rows", 0), last=info.get("last"),
                   overlap=info.get("overlap", 0), agreement=info.get("agreement"))
        if event:
            effective, cash, source = event
            row.update(effective=effective, cash_per_share=cash, filing=source)
            if info:
                row["calendar_gap_days"] = (date.fromisoformat(effective)
                                            - date.fromisoformat(info["last"])).days
        if ticker in MIXED:
            row["filing"] = MIXED[ticker]
        rows.append(row)
    priority = ["verify_terminal_basis", "cross_check_cash_exit_history",
                "resolve_non_cash_consideration", "verify_issuer_and_exit",
                "cross_check_history", "source_history", "recheck_previous_alias",
                "outside_previous_gap_list"]
    rows.sort(key=lambda r: (priority.index(r["task"]), -r["archived_rows"], r["ticker"]))
    summary = dict(provider_as_of=manifest["generated"], development_audit_as_of=intelligence["inputs"],
                   members=len(symbols), priced_members=len(symbols - missing),
                   missing=len(missing), previous_gaps=len(unresolved),
                   both_missing=len(missing & unresolved), prior_aliases=len(missing & recovered),
                   other_provider_gaps=len(missing - unresolved - recovered),
                   prior_gaps_with_provider_series=len(unresolved - missing),
                   tasks=dict(Counter(r["task"] for r in rows)))
    return {"admitted": False, "summary": summary, "rows": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, default=Path("data/phase2/inputs/manifest.json"))
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    public = Path("web/public/data")
    archive = json.loads((public / "retired.json").read_text())
    if archive["secondary"] != json.loads((public / "archive-coverage.json").read_text())["sha256"]:
        raise ValueError("Archive cross-check digest mismatch")
    with Path("data/phase2/sp500_membership.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    result = reconcile(json.loads(args.manifest.read_text()),
                       json.loads((public / "intelligence.json").read_text()), archive, rows)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
