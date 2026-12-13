"""RDY-01. No holdout prices or live account operations."""
import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from lab.discovery.panel import build_panel, load_inputs, FLOWS, _asof
from lab.discovery.signals import score, cs_rank, nw_t
from phase3.recovery import repair
from phase3.expand import expand, _join_periods, KEY
from phase3.sectors import assign
from phase3.models import CONTROLS, END
from followup.agents import propose

SPEC={"kind":"composite","parts":[["rnd_intensity",1],["shareholder_yield",1]]}
FIELDS=["rnd","assets","buybacks","dividends","market_cap"]
RISK=CONTROLS+["size"]


def trailing(facts):
    # Four actual quarters or nine months followed by one reported quarter.
    f=facts[facts.field.isin(FLOWS)&(facts.filed<END)&(facts.filed>=facts.end)]
    cols=KEY+["start","filed","val"]
    q=f.loc[f.kind=="quarter",cols]
    # Fiscal Q4 is knowable at the later of annual and nine-month filings.
    # Keep later direct Q4 disclosures from suppressing earlier derived periods.
    ytd=f.loc[f.kind=="ytd9",cols]
    pair=f.loc[f.kind=="annual",cols].merge(ytd,on=["ticker","field","start"],suffixes=("","_9"))
    pair=pair[(pair.end-pair.end_9).dt.days.between(80,100)]
    q4=pair.assign(start=pair.end_9+pd.Timedelta(days=1),val=pair.val-pair.val_9,
                   filed=pair[["filed","filed_9"]].max(axis=1))[cols]
    q=pd.concat([q,q4],ignore_index=True).sort_values("filed",kind="stable").drop_duplicates(KEY+["start"])
    four=q
    for _ in range(3):
        four=_join_periods(four,q)
    nine=_join_periods(f.loc[f.kind=="ytd9",cols],q)
    bridge=_join_periods(q4,ytd)  # prior Q4 plus current nine months
    t=pd.concat([four,nine,bridge],ignore_index=True)
    t=t[(t.end-t.start).dt.days.between(350,380)&np.isfinite(t.val)]
    return t.sort_values("filed",kind="stable").drop_duplicates(KEY)


def supplement(p,facts):
    t=trailing(facts)
    panel=_asof(t,p[["ticker","date"]],0,456,"")
    wide=p.copy()
    added={}
    for k in sorted(FLOWS):
        if k in panel and k in p:
            mask=p[k].isna()&panel[k].notna()
            added[k]=int(mask.sum())
            wide.loc[mask,k]=panel.loc[mask,k]
    return wide,added


def legs(p):
    a=p.rnd/p.assets.where(p.assets>0)
    b=(p.buybacks+p.dividends)/p.market_cap.where(p.market_cap>0)
    return cs_rank(a,p.date),cs_rank(b,p.date)


def coverage(p,valid):
    return float(valid.groupby(p.date).sum().div(p.groupby("date").member_count.first()).mean())


def adjusted(g,values):
    x=np.column_stack([g[RISK].rank(pct=True),pd.get_dummies(g.sector,dtype=float)])
    y=values.rank(pct=True).to_numpy()
    return y-x@np.linalg.lstsq(x,y,rcond=None)[0]


def stats(ic):
    s=pd.Series(ic,dtype=float).dropna().sort_index()
    t=nw_t(s)
    years={str(y):float(s[s.index.year!=y].mean()) for y in sorted(set(s.index.year))} if len(s) and len(set(s.index.year))>1 else {}
    return dict(months=len(s),mean=float(s.mean()) if len(s) else None,t=float(t) if np.isfinite(t) else None,
                omit_year=years,monthly={str(d.date()):float(v) for d,v in s.items()})


def study(p,legacy=False):
    assert (p.exit_date<END).all() and (p.date<p.exit_date).all()
    a,b=legs(p)
    s=score(p,SPEC) if legacy else (a+b)/2
    ok=s.notna()
    if not legacy:
        ok=ok&p[RISK+["sector"]].notna().all(axis=1)
        ok=ok&(ok.groupby([p.date,p.sector]).transform("sum")>=5)
    frame=p[ok].copy()
    frame["combo"],frame["rd"],frame["payout"]=s[ok],a[ok],b[ok]
    keys=["combo"] if legacy else ["combo","rd","payout"]
    scores={k:{} for k in keys}
    skipped=[]
    for d,g in frame.groupby("date"):
        if g.fwd.isna().any():
            skipped.append(str(d.date()))
            continue
        if len(g)<50:
            continue
        v=g[keys+["fwd"]]
        z=v.rank().to_numpy() if legacy else adjusted(g,v)
        for i,k in enumerate(keys):
            if min(z[:,i].std(),z[:,-1].std())>1e-10:
                scores[k][d]=np.corrcoef(z[:,i],z[:,-1])[0,1]
    out={k:stats(v) for k,v in scores.items()}
    rate=coverage(p,ok)
    c=out["combo"]
    gate=bool(not legacy and rate>=.5 and c["t"] is not None and c["t"]>=3.197 and
              len(c["omit_year"])==8 and min(c["omit_year"].values())>0)
    return dict(eligible=len(frame),coverage=rate,missing_exits=int(frame.fwd.isna().sum()),
                monthly_eligible={str(d.date()):int(v) for d,v in ok.groupby(p.date).sum().items()},
                skipped=skipped,statistics=out,criteria_met=gate)


def prepare(inp,lag=0):
    p=build_panel(inp,"2012-01-01","2019-12-31",lag_days=lag)
    p=p[p.exit_date<END].sort_values(["date","ticker"]).reset_index(drop=True)
    p["sector"]=assign(p,inp.cik)
    p["size"]=np.log(p.market_cap.where(p.market_cap>0))
    return p.replace([np.inf,-np.inf],np.nan)


def main():
    root=Path("data/phase2/inputs")
    membership=Path("data/phase2/sp500_membership.csv")
    inp=load_inputs(root,membership)
    for key in ["prices","closes","volume","split_after"]:
        f=getattr(inp,key)
        setattr(inp,key,f.loc[f.index<END].copy())
    # Undo later unit changes in both quoted closes and cumulative split basis.
    scale=inp.split_after.iloc[-1].copy()
    inp.closes=inp.closes.mul(scale)
    inp.split_after=inp.split_after.div(scale)
    inp.facts=inp.facts[inp.facts.filed<END].copy()
    original=study(prepare(inp),True)
    annual=expand(inp)
    repairs=repair(inp)
    for symbol,item in repairs["details"].items():
        inp.cik.loc[inp.cik.ticker==symbol,"cik"]=str(item["cik"])
    p=prepare(inp)
    strict=study(p)
    wide,added=supplement(p,inp.facts)
    requirements={"priced":p.price.gt(0),"reported_rd":p.rnd.notna()&p.assets.gt(0),
                  "market_value":p.market_cap.gt(0),"dividends":p.dividends.notna(),
                  "buybacks":p.buybacks.notna(),"controls":p[RISK+["sector"]].notna().all(axis=1)}
    stages={}
    complete=pd.Series(True,index=p.index)
    for k,mask in requirements.items():
        complete &= mask
        stages[k]=dict(count=int(complete.sum()),coverage=coverage(p,complete))
    groups={str(k):dict(priced=len(g),missing={n:int(g[n].isna().sum()) for n in FIELDS})
            for k,g in p.groupby(p.sector.fillna("Unclassified"))}
    paths=[root/name for name in ["prices.csv.gz","splits.csv","sec_facts.csv.gz","cik_map.csv","manifest.json"]]
    paths+=[membership,Path("data/phase3/sic.csv"),Path("docs/RDY-01.md"),Path("followup/agents.py"),Path("followup/rd.py")]
    hashes={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    result=dict(protocol="RDY-01",historical_t=2.767,scope="Reused development years only",
                promotion=False,hashes=hashes,original=original,repaired=study(p,True),primary=strict,
                lag90=study(prepare(inp,90)),annual=annual,cumulative_coverage=stages,sector_missingness=groups,
                added_field_months=added,trailing_sensitivity=study(wide),agents=propose(p,adjusted))
    dest=Path("research_search/rd")
    dest.mkdir(parents=True,exist_ok=True)
    file=dest/(hashes[str(root/"manifest.json")][:12]+"-"+hashes["followup/rd.py"][:8]+"-"+hashes["followup/agents.py"][:8]+".json")
    data=json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n"
    if file.exists() and file.read_text()!=data:
        raise ValueError("Conflicting research record")
    file.write_text(data)
    for k in ["original","repaired","primary","lag90","trailing_sensitivity"]:
        r=result[k]
        print("RDY",k,r["coverage"],r["eligible"],r["statistics"]["combo"]["t"])
    print("STAGES",stages,"MONTHS",strict["statistics"]["combo"]["months"])
    print("SUPPLEMENT",added,"AGENTS",len(result["agents"]["trials"]),file)


if __name__=="__main__":
    main()
