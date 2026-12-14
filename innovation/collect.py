"""Small, versioned disclosure supplement. Never overwrite a reported amount."""
import gzip
import json
import time
from pathlib import Path
import pandas as pd
import requests
from lab.sec_agent import user_agent
from lab.discovery.panel import FIELDS

# IPO 2016 utility grants, May 30 2017. Named corporate assignees only.
SOURCE="https://ptacts.uspto.gov/ptacts/public-informations/petitions/1488494/download-documents?artifactId=kduCs86NnqS9v4Dl5U5ySxtEFFbexeUScWJo9pGEKwk3p4-l2frlan8#page=2"
GRANTS=dict(IBM=8023,INTC=3414,QCOM=3118,GE=2566,MSFT=2558,AAPL=2101,
            JNJ=932,TXN=887,MU=882,HON=820,BA=1052,CAT=503,PG=397,GLW=394,
            ADBE=352,NVDA=350,AMD=212,PFE=152,BMY=111)
EXTRA={"PaymentsOfDividendsCommonStock":"common_dividends",
       "PaymentsForRepurchaseOfEquity":"equity_repurchases",
       "PaymentsToAcquireBusinessesNetOfCashAcquired":"acquisitions",
       "ShareBasedCompensation":"stock_compensation",
       "AdvertisingExpense":"advertising","InterestExpense":"interest",
       "DepreciationDepletionAndAmortization":"dda",
       "PaymentsToAcquireIntangibleAssets":"intangibles",
       "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost":"rd_ex_ipr",
       "PaymentsOfDividendsPreferredStockAndPreferenceStock":"preferred_dividends"}
TAGS={**{tag:k for k in ["rnd","buybacks","dividends","capex"] for tag in FIELDS[k]},**EXTRA}
CACHE=Path("innovation/disclosures.json")


def extract(obj,ticker,cik):
    if int(obj["cik"])!=int(cik):
        raise ValueError("CIK mismatch")
    rows=[]
    for tag in TAGS:
        items=obj["facts"].get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[])
        for item in items:
            if item.get("form") not in ("10-K","10-K/A","10-Q","10-Q/A") or not item.get("start"):
                continue
            if not "2009-01-01"<=item["end"]<=item["filed"]<"2020-01-01":
                continue
            days=(pd.Timestamp(item["end"])-pd.Timestamp(item["start"])).days
            if 350<=days<=380 and item.get("val") is not None:
                rows.append([ticker,int(cik),tag,item["start"],item["end"],item["filed"],item["val"],item["accn"]])
    return rows


def collect():
    ids=pd.read_csv("data/phase2/inputs/cik_map.csv").set_index("ticker").cik
    rows=[]
    used=0
    for ticker in GRANTS:
        cik=int(ids[ticker])
        time.sleep(.4)
        with requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                          headers={"User-Agent":user_agent(),"Accept-Encoding":"gzip"},stream=True,timeout=45) as r:
            r.raise_for_status()
            blob=r.raw.read(min(12_000_000,64_000_000-used)+1,decode_content=False)
            used+=len(blob)
            if used>64_000_000 or len(blob)>12_000_000:
                raise ValueError("SEC transfer budget reached")
            if r.headers.get("Content-Encoding")=="gzip":
                blob=gzip.decompress(blob)
            records=extract(json.loads(blob),ticker,cik)
            if not records:
                raise ValueError("No annual disclosures for "+ticker)
            rows.extend(records)
    frame=pd.DataFrame(rows,columns=["ticker","cik","tag","start","end","filed","val","accn"])
    first=frame.sort_values(["ticker","tag","end","filed","accn"]).drop_duplicates(["ticker","tag","start","end"])
    first.to_json(CACHE,orient="split",index=False)
    print("DISCLOSURES",len(first),used,first.tag.value_counts().to_dict(),flush=True)


if __name__=="__main__" and not CACHE.exists():
    collect()
