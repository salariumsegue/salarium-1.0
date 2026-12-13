"""Cross-check retired symbols. Keep licensed quotes off the public branch."""
from pathlib import Path
from hashlib import sha256
import json
import pandas as pd
import numpy as np
import requests
from scripts.audit_secondary_prices import extract, ARCHIVE

SOURCE = "https://github.com/Johnbrick123/sp500-data/releases/download/data/prices.parquet"
# Cash per ordinary share at merger completion. No inferred dividends or fill prices.
EVENTS = {
    "MON": ("2018-06-07",128,"https://www.sec.gov/Archives/edgar/data/876661/000087666118000681/ruleprovisionnotice.htm"),
    "CA": ("2018-11-05",44.50,"https://www.sec.gov/Archives/edgar/data/356028/000119312518317918/d631849d8k.htm"),
    "EVHC": ("2018-10-11",46,"https://www.sec.gov/Archives/edgar/data/1678531/000119312518297466/d637722dex991.htm"),
}


def bounded(url, dest, limit):
    digest = sha256()
    with requests.get(url,stream=True,timeout=90) as response:
        response.raise_for_status()
        if int(response.headers.get("Content-Length",0))>limit:
            raise ValueError("Archive exceeds budget")
        with dest.open("wb") as out:
            for chunk in response.iter_content(262144):
                if out.tell()+len(chunk)>limit:
                    raise ValueError("Archive exceeded streaming limit")
                digest.update(chunk)
                out.write(chunk)
    return digest.hexdigest()


def audit(table, members, raw, missing):
    table=table.copy()
    table["label"]=table.ticker
    table["ticker"]=table.ticker.str.replace(r"-[0-9]{6}$","",regex=True)
    table["date"]=pd.to_datetime(table.date)
    table=table[table.ticker.isin(missing)&table.date.between("2010-01-01","2019-12-31")]
    table=table[np.isfinite(table.adj_close)&(table.adj_close>0)&table.source.notna()&
                ~table.source.str.contains("carried",case=False,na=False)]
    g=table.merge(members,on="ticker")
    g=g[(g.date>=pd.to_datetime(g.start))&(g.end.isna()|(g.date<pd.to_datetime(g.end)))]
    rows={}
    for ticker,f in g.groupby("ticker"):
        if f.label.nunique()!=1 or f.date.duplicated().any():
            continue
        x=f.sort_values("date").set_index("date")
        y=raw[raw.ticker==ticker].set_index("date")
        both=pd.concat([x.adj_close,y.close],axis=1,join="inner").sort_index()
        delta=both.pct_change(fill_method=None).dropna()
        agreement=float((abs(delta.iloc[:,0]-delta.iloc[:,1])<=.002).mean()) if len(delta)>=100 else None
        rows[ticker]=dict(label=x.label.iloc[0],rows=len(x),sources=sorted(x.source.unique()),
                          last=str(x.index.max().date()),overlap=len(delta),agreement=agreement)
    return rows


if __name__=="__main__":
    path=Path("prices.parquet")
    digest=bounded(SOURCE,path,270_000_000)
    print("TRANSFER",path.stat().st_size,digest,flush=True)
    check=bounded(ARCHIVE,Path("raw.csv"),40_000_000)
    if check!=json.loads(Path("web/public/data/archive-coverage.json").read_text())["sha256"]:
        raise ValueError("Secondary archive changed")
    members=pd.read_csv("data/phase2/sp500_membership.csv")
    missing=set(json.loads(Path("web/public/data/intelligence.json").read_text())["recovery"]["unresolved"])
    raw=extract(Path("raw.csv").read_bytes(),members,missing)
    table=pd.read_parquet(path,columns=["date","ticker","source","adj_close"])
    result=audit(table,members,raw,missing)
    passed=sorted(t for t,r in result.items() if (r["agreement"] or 0)>=.95)
    report=dict(source=SOURCE,sha256=digest,secondary=check,matched=len(result),
                rows=sum(r["rows"] for r in result.values()),checked=passed,
                events=EVENTS,admitted=False,details=result)
    print("ARCHIVE4",len(result),report["rows"],passed)
    for k in EVENTS:
        print("EVENT4",k,result.get(k))
    Path("retired.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    import base64,zlib
    data=base64.b64encode(zlib.compress(Path("retired.json").read_bytes())).decode()
    for i in range(0,len(data),1200):
        print("SUMMARY4",data[i:i+1200])
