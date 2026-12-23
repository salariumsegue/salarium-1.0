"""Fill only absent Dec 22 bars in later runs. Never overwrite a native bar."""
import json
from math import isfinite
from pathlib import Path

import pandas as pd


DAY = pd.Timestamp("2026-12-22")
NEXT = pd.Timestamp("2026-12-23")
SOURCE = Path(__file__).resolve().parents[2] / "close_audit" / "reference-2026-12-22.json"


def restore_session(history, archive=SOURCE):
    if history.empty or history.date.max() < NEXT or history.date.min() > DAY:
        return history
    anchors = history.loc[history.date == NEXT].set_index("ticker")
    missing = set(anchors.index) - set(history.loc[history.date == DAY, "ticker"])
    if not missing:
        return history
    records = json.loads(archive.read_text())["bars"]
    restored = []
    for ticker in sorted(missing & records.keys()):
        op, high, low, close, volume, reference = records[ticker]
        anchor = anchors.loc[ticker]
        if not all(isfinite(v) and v > 0 for v in
                   (op, high, low, close, volume, reference, anchor.close, anchor.adj_close)):
            raise ValueError(f"Invalid recovery record for {ticker}")
        if not (low <= close <= high and low <= op <= high):
            raise ValueError(f"Invalid recovery range for {ticker}")
        # Rebase on the next trading day's close for later splits and distributions.
        # Only verified pairs with no Dec 23 corporate action were archived.
        factor = anchor.close / reference
        if abs(factor - 1) < 1e-5:
            factor = 1.
        restored.append(dict(date=DAY, ticker=ticker, open=op*factor, low=low*factor,
                             high=high*factor, close=close*factor, volume=volume/factor,
                             adj_close=close*factor*anchor.adj_close/anchor.close))
    if not restored:
        return history
    print(f"Restored {len(restored)} missing {DAY.date()} bars from dated reference")
    return pd.concat([history, pd.DataFrame(restored)], ignore_index=True).sort_values(
        ["ticker","date"]).reset_index(drop=True)
