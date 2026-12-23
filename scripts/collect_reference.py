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
    for name in ("SPY","AXTI","MSFT"):
        try:
            resp=requests.get(f"https://api.nasdaq.com/api/quote/{name}/historical",
                params=dict(assetclass="etf" if name=="SPY" else "stocks",fromdate="2026-12-22",todate="2026-12-22",limit=10),
                impersonate="chrome",timeout=10)
            print("Nasdaq",name,resp.status_code,resp.text[:520])
        except Exception as exc:
            print("Nasdaq",type(exc).__name__)
        daily=yf.Ticker(name).history(start="2026-12-22",end="2026-12-23",interval="1h",auto_adjust=False)
        print("Hourly",name,daily.index.size,daily.Volume.sum(),daily.High.max(),daily.Low.min())
