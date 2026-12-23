"""Bounded, read-only validation of the Dec 22, 2026 Yahoo outage."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from curl_cffi import requests
import pandas as pd
import yfinance as yf


import time


def historical(name):
    try:
        time.sleep(0.65)
        resp=requests.get(f"https://api.nasdaq.com/api/quote/{name}/historical",
            params=dict(assetclass="etf" if name in ("SPY","BIL","SMH","USO") else "stocks",
                        fromdate="2026-12-21",todate="2026-12-23",limit=5),
            impersonate="chrome",timeout=8)
        if name in ("SPY","AXTI","MSFT"):
            print("Sample",name,resp.text[:870],flush=True)
        if resp.status_code == 429:
            raise RuntimeError("Stop on rate limit")
        if not resp.ok:
            return
        data = resp.json()["data"]
        if not data:
            return
        table = data.get("tradesTable") or data.get("historical") or {}
        rows = table.get("rows",[])
        def num(x):
            return float(str(x).replace("$","").replace(",",""))
        by_day={str(pd.Timestamp(r["date"]).date()):r for r in rows}
        bar=by_day["2026-12-22"]
        values=[num(bar[x]) for x in ("open","high","low","close","volume")]
        anchor=num(by_day["2026-12-23"]["close"]) if "2026-12-23" in by_day else None
        if min(values)>0 and values[2]<=values[3]<=values[1]:
            return [*values,anchor]
    except (ValueError,KeyError,TypeError,requests.exceptions.RequestException):
        return


if __name__ == "__main__":
    seed=json.loads(Path("close_audit/observations/2026-12-22.json").read_text())["closes"]
    names=sorted(set(pd.read_csv("configs/universe_snapshots/2026-07-10_liquid_500.csv").yahoo_symbol)|set(seed))
    probe=["SPY","AXTI","MSFT"]
    bars={t:historical(t) for t in probe}
    if all(bars.values()):
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i in range(0,len(names),15):
                chunk=[k for k in names[i:i+15] if k not in probe]
                bars.update({k:v for k,v in zip(chunk,pool.map(historical,chunk)) if v})
                if i==0 and len(bars)<9:
                    break
                print("BARS",json.dumps({k:bars[k] for k in names[i:i+15] if k in bars}),flush=True)
    print("Historical count",len(bars))
