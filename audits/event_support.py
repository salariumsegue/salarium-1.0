"""Metadata-only feasibility screen. Peer counts are upper bounds, never controls."""
from collections import Counter
import json
from pathlib import Path

import pandas as pd

from lab.discovery.panel import build_panel, load_inputs, restore_discovery_history
from phase3.sectors import assign


def peers():
    inputs = load_inputs(Path("data/phase2/inputs"), Path("data/phase2/sp500_membership.csv"))
    for field in ("prices", "closes", "volume", "split_after"):
        setattr(inputs, field, getattr(inputs, field).loc[:"2019-12-31"].copy())
    inputs.facts = inputs.facts.loc[inputs.facts.filed < "2020-01-01"].copy()
    restore_discovery_history(inputs)
    panel = build_panel(inputs, "2012-01-01", "2019-12-31", labels=False)
    if panel.fwd.notna().any():
        raise ValueError("Unexpected return labels")
    panel = panel[["date", "ticker", "market_cap"]].sort_values(["date", "ticker"]).reset_index(drop=True)
    panel["sector"] = assign(panel, inputs.cik)
    links = inputs.cik[["ticker", "cik"]].copy()
    links["cik"] = pd.to_numeric(links.cik, errors="coerce")
    return panel.merge(links, on="ticker", validate="many_to_one").dropna()


def assess(sample, panel):
    if set(sample["inspected"]) & set(sample["deferred"]):
        raise ValueError("Partial archive")
    rows = []
    for event in sample["events"]:
        if str(event["cik"]) not in sample["inspected"]:
            raise ValueError("Uninspected issuer")
        filed = pd.Timestamp(event["filed"])
        days = panel.date[panel.date < filed]
        day = days.max()
        available = panel.loc[panel.date.eq(day)]
        firm = available.loc[available.cik.eq(event["cik"])]
        n = None
        if len(firm) == 1 and (filed - day).days <= 35:
            company = firm.iloc[0]
            close = available.loc[(available.sector == company.sector)
                                  & (available.cik != company.cik)
                                  & available.market_cap.between(company.market_cap / 2, company.market_cap * 2)]
            n = int(close.cik.nunique())
        rows.append(dict(event, possible_peers=n))
    groups = {}
    for key in ("impairment", "reliability", "restructuring", "mixed"):
        group = [r for r in rows if r["mechanism"] == key]
        groups[key] = dict(events=len(group), issuers=len({r["cik"] for r in group}),
                           years=dict(Counter(r["filed"][:4] for r in group)),
                           with_possible_peers=sum(bool(r["possible_peers"]) for r in group))
    return dict(inspected=len(sample["inspected"]), deferred=len(sample["deferred"]),
                groups=groups, events=rows, eligible_for_return_test=False)


if __name__ == "__main__":
    import sys
    print(json.dumps(assess(json.loads(Path(sys.argv[1]).read_text()), peers()), indent=2))
