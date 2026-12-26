"""Read-only proposal preflight. Never call evaluation or register."""
import json
from pathlib import Path
import pandas as pd
from lab.discovery.run import PROTOCOL, MEMBERSHIP, LEDGER, data_ready
from lab.discovery.panel import load_discovery_inputs, build_panel
from lab.discovery.frontier import enrichment, readiness
from lab.discovery.signals import available_metrics, with_controls, spec_id
from lab.discovery.generator import propose
from lab.discovery.agents import generate
from lab.discovery.adaptive import with_state
from lab.discovery import disclosures


def main():
    config=json.loads(PROTOCOL.read_text())
    start,end=config["discovery"]
    reg=[json.loads(line) for line in (LEDGER/"registry.jsonl").read_text().splitlines() if line]
    results={h["id"]:json.loads((LEDGER/"results"/(h["id"]+".json")).read_text()) for h in reg}
    generation=max(h["generation"] for h in reg)+1
    inp=load_discovery_inputs(Path("data/phase2/inputs"),MEMBERSHIP,Path("data/phase2/alt"))
    for attr in ("prices","closes","volume","split_after"):
        setattr(inp,attr,getattr(inp,attr).loc[:end].copy())
    inp.facts=inp.facts[inp.facts.filed<=pd.Timestamp(end)].copy()
    for attr in ("text","insider"):
        table=getattr(inp,attr)
        if table is not None:
            setattr(inp,attr,table[table.filed<=pd.Timestamp(end)].copy())
    print("RECOVERED", disclosures.augment(inp))
    p=build_panel(inp,start,end,labels=False)
    assert p.fwd.isna().all()
    p=with_controls(p[p.exit_date.notna()].drop(columns="fwd").reset_index(drop=True))
    p=with_state(disclosures.enrich_disclosures(enrichment(p,inp,0),inp),inp.prices["SPY"])
    print("SUPPORT",json.dumps(disclosures.support(p)))
    print("STATE_MONTHS",p.groupby("date").stress.first().value_counts().to_dict())
    ready=readiness(p)
    print("BREADTH",ready,"SEC",p.filter(regex="^sec_").notna().sum().sum())
    print("AGENT_SUPPORT",{k:float((p["research_"+k].notna().groupby(p.date).sum()/
          p.member_count.groupby(p.date).first()).mean()) for k in ("growth","margin_change","cash_change")})
    if generation >= 7:
        ideas, diagnostics = generate(reg, results, generation, config["budget_per_generation"], p)
        print("DESKS",json.dumps(diagnostics["allocated"]))
        print("BUDGET",diagnostics["selected"],"of",diagnostics["budget"])
        print("SCREENED",json.dumps(diagnostics["rejected"]))
        print("NEAR_DUPLICATES",json.dumps(diagnostics["matches"]))
        print("ALTERNATIVE_SUPPORT",json.dumps({k:v for k,v in diagnostics["support"].items()
                                                if k.startswith(("insider_", "filing_"))}))
        print("CANDIDATES", json.dumps(diagnostics["candidates"]))
    else:
        ideas=propose(reg,results,generation,config["budget_per_generation"],available_metrics(p))
    ids={spec_id(h["spec"]) for h in ideas}
    assert len(ids)==len(ideas)<=config["budget_per_generation"]
    assert ids.isdisjoint(h["id"] for h in reg)
    if generation==5:
        assert ideas and any(h["spec"].get("metric","").startswith("research_") for h in ideas)
    # Mirror the production coverage gate without labels, a ledger write or a holdout read.
    ready, deferred = data_ready(ideas, p, {})
    print("DEFERRED", [(h["name"], deferred[h["id"]]) for h in ideas if h["id"] in deferred])
    print("REHEARSAL",generation,len(ready),[(h["id"],h["name"]) for h in ready])
    if generation >= 6 and not ready:
        raise SystemExit("No supported proposals. No trial should be registered.")


if __name__=="__main__":
    main()
