"""Build the corrected historical series from the continuous simulator and adjusted SPY."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
import pandas as pd


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def report(results, spy_file):
    path = Path(results) / "signal_aware_covariance_results.csv"
    meta = Path(results) / "signal_aware_covariance_overall.csv"
    raw = pd.read_csv(path)
    summary = pd.read_csv(meta)
    prices = pd.read_csv(spy_file, parse_dates=["date"])
    spy = prices.query("ticker == 'SPY'").set_index("date").adj_close.sort_index()

    def pick(df, blend):
        return df[(df.exposure_policy == "legacy_risk_scaled") &
                  (df.risk_anchor == "shrinkage_max_diversification") &
                  (df.signal_blend == blend)]

    model, anchor = [pick(raw, b) for b in (.25, 0)]
    starts = pd.to_datetime(model.rebalance_date)
    idx = spy.index.get_indexer(starts)
    if (idx < 0).any() or not (np.diff(idx) == 10).all():
        raise ValueError("Non-contiguous holding periods on SPY calendar")
    if model.holdings.tolist() != anchor.holdings.tolist() or not starts.tolist() == pd.to_datetime(anchor.rebalance_date).tolist():
        raise ValueError("Weight comparison changed baskets or dates")
    sample = spy.iloc[np.r_[idx, idx[-1]+10]]
    if not (sample > 0).all():
        raise ValueError("Missing benchmark")
    nav = np.r_[1, (1 + model.net_return).cumprod()] * 100000
    points = [dict(date=d.date().isoformat(), value=round(a, 6), benchmark_value=round(b, 6))
              for d, a, b in zip(sample.index, nav, 100000 * sample/sample.iloc[0], strict=True)]
    stats = {}
    for name, blend in (("core", .25), ("anchor", 0)):
        row = pick(summary, blend)
        if len(row) != 1:
            raise ValueError("Expected one summary")
        stats[name] = json.loads(row.to_json(orient="records", double_precision=13))[0]
    if not np.isclose((nav[-1]/100000)**(25.2/len(model))-1, stats["core"]["annualized_net_return"]):
        raise ValueError("Return reconciliation error")
    return dict(**stats, points=points, hashes=dict(results=digest(path), summary=digest(meta), spy=digest(spy_file)))


if __name__ == "__main__":
    print(json.dumps(report(*sys.argv[1:]), allow_nan=False, indent=2))
