"""Validate archived chart responses for the first descriptive ranking interval.

Each file is a single daily Yahoo chart JSON response including dividends,
splits and adjusted closes. No network calls. Raw quotes stay outside Git.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import math
import pandas as pd
from scripts.check_forward_record import advance, digest


def validate(response, ticker, dates, marks):
    if response["meta"]["symbol"] != ticker.replace(".", "-"):
        raise ValueError(f"Unexpected symbol {ticker}")
    stamps = response["timestamp"]
    if [datetime.fromtimestamp(t, timezone.utc).date().isoformat() for t in stamps] != dates:
        raise ValueError(f"Session gap for {ticker}")
    raw = response["indicators"]["quote"][0]["close"]
    adjusted = response["indicators"]["adjclose"][0]["adjclose"]
    if len(raw) != len(dates) or len(adjusted) != len(dates) or any(
            v is None or not math.isfinite(v) or v <= 0 for v in raw + adjusted):
        raise ValueError(f"Incomplete prices for {ticker}")
    if any(abs(raw[i] - marks[i]) > 0.000051 for i in (0, -1)):
        raise ValueError(f"Endpoint discrepancy for {ticker}")
    actions = response.get("events", {})
    if set(actions) - {"dividends"}:
        raise ValueError(f"Manual corporate action review required for {ticker}")
    dividends = {row["date"]: row["amount"] for row in actions.get("dividends", {}).values()}
    if not set(dividends) <= set(stamps):
        raise ValueError(f"Unexpected dividend date for {ticker}")
    for i in range(1, len(stamps)):
        ratio = (adjusted[i-1] / raw[i-1]) / (adjusted[i] / raw[i])
        if abs(ratio - (1 - dividends.get(stamps[i], 0) / raw[i-1])) > 0.00001:
            raise ValueError(f"Unexplained adjustment for {ticker} on {dates[i]}")
    return adjusted[-1] / adjusted[0] - 1


def verify(roster, archive, vintage):
    period = roster["periods"][0]
    names = [r["ticker"] for r in roster["days"][period["signal_date"]]["rows"]] + ["BIL"]
    dates = [advance(period["entry_date"], i) for i in range(11)]
    if dates[-1] != period["exit_date"]:
        raise ValueError("Incorrect holding period")
    data = Path("web/public/data")
    challenge = json.loads((data / "visitor/challenge.json").read_text())
    book = json.loads((data / "paper_portfolios.json").read_text())
    core = next(p for p in book["portfolios"] if p["key"] == "core")
    cash = {r["date"]: h["price"] for r in core["observations"] for h in r["holdings"] if h["ticker"] == "BIL"}
    rows = []
    for name in names:
        if name == "BIL":
            marks = [cash[d] for d in (dates[0], dates[-1])]
        else:
            pos = challenge["tickers"].index(name)
            marks = [challenge["closes"][challenge["dates"].index(d)][pos] for d in (dates[0], dates[-1])]
        path = archive / (name + ".json")
        raw = json.loads(path.read_bytes())["chart"]["result"][0]
        rate = validate(raw, name, dates, marks)
        rows.append(dict(ticker=name, entry_date=dates[0], exit_date=dates[-1],
                         total_return=rate, vintage=vintage, verified=True, source="Yahoo chart " + digest(path)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("vintage")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    verify(json.loads(args.roster.read_text()), args.archive, args.vintage).to_csv(args.out, index=False, mode="x")
