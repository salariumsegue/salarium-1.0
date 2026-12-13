"""Exploratory cash conversion study outside the locked forecast family."""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from lab.fundamentals import load_cache, SEED
from lab.ledger import load, save, sha, ROOT
from lab.study import CONTROLS, standardized
from src.forward_paper import atomic_json_dump

FOLDER = Path("cashflow_ledger")
PUBLIC = Path("web/public/data/cashflow.json")


def factors(cache, issuers, tickers, day):
    rows = {}
    for ticker in sorted(tickers):
        record = cache.get(ticker,{})
        if record.get("cik") != issuers.get(ticker) or not issuers.get(ticker):
            continue
        if record.get("retrieved","9999") > day:
            continue
        eligible = [r for r in record.get("annual",[]) if r["filed"] < day
                    and 0 <= (date.fromisoformat(day)-date.fromisoformat(r["end"])).days <= 550]
        if not eligible:
            continue
        r = max(eligible,key=lambda r:(r["end"],r["filed"]))
        if any(r.get(k) is None or not np.isfinite(r[k]) for k in ("cfo","assets","income")) or r["assets"]<=0:
            continue
        rows[ticker] = dict(conversion=(r["cfo"]-r["income"])/r["assets"],
                            operating_cash=r["cfo"]/r["assets"], filed=r["filed"], accession=r["accession"])
    return rows


def evaluate(snapshot, signal, result):
    panel = pd.DataFrame.from_dict(snapshot["rows"],orient="index")[["conversion","operating_cash"]]
    panel["realized"] = pd.Series(result["labels"])
    sample = panel.dropna()
    if len(sample) < .95*len(panel):
        return dict(status="insufficient labels", count=len(sample))
    controls = pd.DataFrame.from_dict(signal["features"],orient="index").loc[sample.index,CONTROLS]
    z = standardized(sample,controls)
    return dict(status="exploratory", count=len(z), end=result["end"],
                ic=z.drop(columns="realized").mul(z.realized,axis=0).mean().to_dict())


def main():
    now = datetime.now(ZoneInfo("America/New_York"))
    day = load("web/public/data/lab.json")["date"]
    source = ROOT/"signals"/f"{day}.json"
    signal = load(source)
    rows = factors(load_cache(),load(SEED)["issuers"],signal["scores"],day)
    dest = FOLDER/"signals"/source.name
    delay = (now.date()-date.fromisoformat(day)).days
    if not dest.exists() and len(rows)>=100 and (delay==0 or (0<delay<=2 and now.weekday()>=5)):
        save(dest,dict(date=day, recorded=now.isoformat(), source=sha(source), rows=rows))
    for path in sorted((FOLDER/"signals").glob("*.json")):
        outcome = ROOT/"outcomes"/path.name
        report = FOLDER/"results"/path.name
        if outcome.exists() and not report.exists():
            raw = ROOT/"signals"/path.name
            snapshot, result = load(path),load(outcome)
            if snapshot["source"] != sha(raw) or result["signal_hash"] != sha(raw):
                raise ValueError("Cash-flow source changed")
            if pd.Timestamp(snapshot["recorded"]) >= pd.Timestamp(result["entry"]+" 09:00",tz="America/New_York"):
                raise ValueError("Late cash-flow prediction")
            save(report,dict(forecast=sha(path),**evaluate(snapshot,load(raw),result)))
    results = sorted((FOLDER/"results").glob("*.json"))
    summary = dict(date=day, eligible=len(signal["scores"]), covered=len(rows), threshold=100,
                   forecasts=len(list((FOLDER/"signals").glob("*.json"))), settled=len(results),
                   status="recorded" if dest.exists() else "waiting",
                   latest=load(results[-1]) if results else None)
    atomic_json_dump(summary,PUBLIC)
    print("CASH FLOW",summary)


if __name__ == "__main__":
    main()
