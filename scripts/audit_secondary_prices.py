"""Secondary quote archive for missing past members. Never feed raw closes to return models."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import pandas as pd
import requests
from io import BytesIO

ARCHIVE = "https://raw.githubusercontent.com/kubowania/all_stocks_5yrs/0b9366f4892dab342c525d2f2d67fadcda60c736/all_stocks_5yr.csv"


def extract(source, members, missing):
    table=pd.read_csv(BytesIO(source))
    table.columns=[k.strip().lower() for k in table.columns]
    table=table.rename(columns={"name":"ticker"})
    table["date"]=pd.to_datetime(table.date)
    table=table[table.date.between("2013-01-01","2018-02-28")].copy()
    table=table[table.ticker.isin(missing)]
    table=table[np.isfinite(table.close) & table.close.gt(0) & table.volume.gt(0)]
    if table.duplicated(["ticker","date"]).any():
        raise ValueError("Ambiguous duplicate quote")
    panel=table.merge(members,on="ticker")
    start=pd.to_datetime(panel.start)
    end=pd.to_datetime(panel.end)
    panel=panel[(panel.date>=start)&(end.isna()|(panel.date<end))]
    if panel.duplicated(["date","ticker"]).any():
        raise ValueError("Overlapping membership spells")
    return panel[["ticker","date","close","volume"]].sort_values(["ticker","date"])


def main():
    raw=requests.get(ARCHIVE,timeout=90)
    raw.raise_for_status()
    members=pd.read_csv("data/phase2/sp500_membership.csv")
    from phase3.recovery import RENAMES
    base=json.loads(Path("data/phase2/inputs/manifest.json").read_text())
    result=extract(raw.content,members,set(base["prices"]["missing"])-set(RENAMES))
    if result.ticker.nunique()<1:
        raise ValueError("No missing names matched")
    # Keep raw rows locally only. Published evidence contains counts, ranges and checksums.
    directory=Path("data/phase3/quarantine")
    directory.mkdir(exist_ok=True,parents=True)
    result.to_csv(directory/"close.csv",index=False)
    rows=[]
    for ticker,g in result.groupby("ticker"):
        rows.append(dict(ticker=ticker,first=str(g.date.min().date()),last=str(g.date.max().date()),
                         rows=len(g),digest=sha256(g.to_csv(index=False).encode()).hexdigest()))
    summary=dict(source=ARCHIVE,sha256=sha256(raw.content).hexdigest(),symbols=len(rows),rows=len(result),
                 files=rows,admitted=False,reason="Ticker and membership match only. Corporate actions, identifiers and delisting proceeds remain unverified.")
    print("QUARANTINE",len(rows),len(result),sorted(result.ticker.unique()))
    Path("web/public/data/archive-coverage.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    main()
