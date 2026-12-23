"""Bounded, read-only validation of the Dec 22, 2026 Yahoo outage."""
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from curl_cffi import requests
import pandas as pd
import yfinance as yf


def quote(name):
    try:
        start = int(pd.Timestamp("2026-12-23", tz="America/New_York").timestamp())
        observed = []
        for interval in ("1d","1h"):
            resp = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{name}",
                params=dict(period1=start, period2=start+86400, interval=interval, events="div,splits,capitalGains"),
                impersonate="chrome", timeout=8)
            resp.raise_for_status()
            item = resp.json()["chart"]["result"][0]
            meta = item["meta"]
            if (meta["symbol"] != name or meta["currency"] != "USD" or
                not start <= item["timestamp"][0] < start+86400 or item.get("events")):
                return
            observed.append(float(meta["chartPreviousClose"]))
            if interval == "1h":
                observed.append(float(meta["previousClose"]))
        if len(set(observed)) == 1 and isfinite(observed[0]) and observed[0] > 0:
            return observed[0]
    except Exception:
        return


if __name__ == "__main__":
    verified = json.loads(Path("close_audit/observations/2026-12-22.json").read_text())["closes"]
    names = sorted(set(pd.read_csv("configs/universe_snapshots/2026-07-10_liquid_500.csv").yahoo_symbol) | set(verified))
    raw = yf.download(["SPY","AXTI","BIL"],start="2026-12-18",end="2026-12-24",actions=True,
                      keepna=True,auto_adjust=False,progress=False,threads=False)
    print("Daily series",raw["SPY"] if "SPY" in raw else raw.xs("SPY",axis=1,level=1).to_dict("index"))
    with ThreadPoolExecutor(max_workers=5) as pool:
        refs = {k:v for k,v in zip(names,pool.map(quote,names)) if v}
    for name,value in verified.items():
        if name not in refs or abs(value-refs[name]) > 0.0001 + 1e-7*value:
            print("Check",name,value,refs.get(name))
    print("Reference pairs",len(refs))
    for i in range(0,len(refs),30):
        print("PREV",json.dumps(dict(list(refs.items())[i:i+30])))
