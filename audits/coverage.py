"""Historical SEC support and issuer-recovery audit; does not score returns."""
import argparse
import json
from pathlib import Path

import pandas as pd

from innovation.research import annual, states
from lab.discovery.panel import load_inputs, members_on
from phase3.recovery import repair


def audit(inputs):
    end = pd.Timestamp("2019-12-31")
    for key in ("prices", "closes", "volume", "split_after"):
        setattr(inputs, key, getattr(inputs, key).loc[:end].copy())
    inputs.facts = inputs.facts[inputs.facts.filed <= end].copy()
    recovery = repair(inputs)
    latest = annual(inputs.facts)
    fields = ["rnd", "dividends", "buybacks"]
    rows = {}
    for year in range(2010, 2019):
        eligible = sorted(members_on(inputs.membership, pd.Timestamp(year+1, 6, 30)))
        snapshot = latest[latest.year.eq(year)].set_index("ticker")
        snapshot = snapshot.reindex(index=eligible, columns=fields)
        rows[year] = {
            "members": len(eligible),
            "fields": {key: states(snapshot[key]) for key in fields},
        }
    return {"scope": "Full index membership at June 30 following fiscal year",
            "missing_definition": "No eligible filing, not proof of zero or nonreporting",
            "annual_coverage": rows, "recovery": recovery}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", type=Path, default=Path("data/phase2/inputs"))
    args = parser.parse_args()
    print(json.dumps(audit(load_inputs(args.inputs, Path("data/phase2/sp500_membership.csv"))), indent=2))
