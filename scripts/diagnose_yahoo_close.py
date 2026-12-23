"""Read-only provider diagnostic. No bars from this script enter the ledger."""
from datetime import date, timedelta
import sys
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf


def report(target):
    for symbol in ("SPY", "BIL", "AAPL", "MSFT", "USO"):
        try:
            ticker = yf.Ticker(symbol)
            daily = ticker.history(period="5d", auto_adjust=False, actions=False, raise_errors=True)
            print(symbol, "5d daily through", daily.index.max())
            hit = daily[daily.index.date == target]
            print(symbol, "target fields", hit.notna().sum().to_dict())
            meta = ticker.history_metadata
            when = meta.get("regularMarketTime")
            if isinstance(when, (float, int)):
                when = pd.Timestamp(when, unit="s", tz=ZoneInfo("America/New_York"))
            print(symbol, "regular market time", when)
            hourly = ticker.history(start=str(target), end=str(target + timedelta(days=1)),
                                    interval="1h", auto_adjust=False, actions=False)
            print(symbol, "intraday through", hourly.index.max(), "rows", len(hourly))
        except Exception as exc:
            print(symbol, "diagnostic unavailable", type(exc).__name__)


if __name__ == "__main__":
    report(date.fromisoformat(sys.argv[1]))
