"""Historical operating outcomes only. Never read prices or trading returns."""
import hashlib
import json
from pathlib import Path
import pandas as pd
import numpy as np
from lab.discovery.panel import normalize_facts, members_on
from innovation.collect import CACHE, EXTRA, GRANTS, SOURCE, TAGS
from innovation.mechanisms import DRIVERS, discover

ROOT=Path("data/phase2/inputs")
END=pd.Timestamp("2020-01-01")


def states(s):
    return {"unreported":int(s.isna().sum()),"explicit_zero":int(s.eq(0).sum()),
            "positive":int(s.gt(0).sum()),"negative":int(s.lt(0).sum())}


def annual(f):
    f=f[(f.kind=="annual")&(f.filed<END)&(f.filed>=f.end)].copy()
    f["year"]=f.end.dt.year
    # Uniform June 30 snapshot after each fiscal end year.
    f=f[f.filed<pd.to_datetime((f.year+1).astype(str)+"-06-30")]
    ids=["ticker","year","start","end"]
    annual=f.sort_values("filed").drop_duplicates(ids+["field"])
    a=annual.pivot(index=ids,columns="field",values="val").reset_index()
    return a.sort_values("end").drop_duplicates(["ticker","year"],keep="last")


def transitions(a,members):
    a=a[a.year.between(2010,2018)].copy()
    a["margin"]=a.operating_income/a.revenue.where(a.revenue>0)
    a["cash_margin"]=a.cfo/a.revenue.where(a.revenue>0)
    nxt=a[["ticker","year","start","margin","cash_margin","revenue","gross_profit"]].copy()
    nxt["year"]-=1
    x=a[a.year<2018].merge(nxt,on=["ticker","year"],how="left",suffixes=("","_next"))
    x=pd.concat([g[g.ticker.isin(members_on(members,pd.Timestamp(int(y)+1,6,30)))]
                 for y,g in x.groupby("year")],ignore_index=True)
    valid=(x.start_next-x.end).dt.days.eq(1)
    sales=x.revenue.where(x.revenue>0)
    x["growth"]=(x.revenue_next/sales-1).where(valid)
    x["margin_change"]=(x.margin_next-x.margin).where(valid)
    x["cash_change"]=(x.cash_margin_next-x.cash_margin).where(valid)
    x["efficiency"]=((x.gross_profit_next-x.gross_profit)/x.rnd.where(x.rnd>0)).where(valid)
    for k in DRIVERS:
        x[k]=x[k]/sales
    return x.replace([np.inf,-np.inf],np.nan)


def pilot(annuals):
    rows={}
    for symbol,count in GRANTS.items():
        f=annuals[(annuals.ticker==symbol)&(annuals.year==2015)]
        rd=float(f.rnd.iloc[0]) if len(f) and pd.notna(f.rnd.iloc[0]) else None
        rows[symbol]=dict(grants_2016=count,rd_2015_usd=rd,
                          grants_per_billion=count*1e9/rd if rd and rd>0 else None)
    v=[r["grants_per_billion"] for r in rows.values() if r["grants_per_billion"] is not None]
    return dict(source=SOURCE,publication="2017-05-30",matched=len(v),issuers=rows,
                median=float(np.median(v)) if v else None)


def analyze(x):
    rows={}
    for year,g in x.groupby("year"):
        r=g[g.rnd>0]
        both=r.dropna(subset=["growth"])
        rows[str(year)]=dict(eligible=len(g),positive=len(r),observed=len(both),
            usable_efficiency=int(r.efficiency.count()),
            median_incremental_gross_profit_per_rd=float(r.efficiency.median()) if r.efficiency.count() else None,
            rank_correlation=float(both.rnd.rank().corr(both.growth.rank())) if len(both)>=50 else None)
    return rows


def main():
    mapping=pd.read_csv(ROOT/"cik_map.csv",dtype={"cik":"string"})
    # Avoid attributing one consolidated filing twice to multiple share classes.
    mapping=mapping.dropna(subset=["cik"]).sort_values("ticker").drop_duplicates("cik")
    raw=pd.read_csv(ROOT/"sec_facts.csv.gz",low_memory=False)
    raw=raw[raw.filed.lt("2020-01-01")].copy()
    supplement=pd.read_json(CACHE,orient="split",convert_dates=False)
    if not set(supplement.ticker)==set(GRANTS) or not (supplement.filed<"2020-01-01").all():
        raise ValueError("Invalid historical supplement")
    old=raw[["cik","tag","start","end"]].drop_duplicates()
    recovered=supplement.merge(old,how="left",indicator=True,on=list(old.columns))
    recovered=recovered[recovered._merge=="left_only"]
    extra=supplement[supplement.tag.isin(EXTRA)].copy()
    extra["field"]=extra.tag.map(EXTRA)
    for k in ["start","end","filed"]:
        extra[k]=pd.to_datetime(extra[k])
    extra["kind"]="annual"
    plain=supplement[~supplement.tag.isin(EXTRA)].assign(unit="USD")
    facts=normalize_facts(pd.concat([raw,plain],ignore_index=True).drop(columns="ticker"),mapping)
    a=annual(pd.concat([facts,extra[facts.columns]],ignore_index=True))
    membership=Path("data/phase2/sp500_membership.csv")
    x=transitions(a,pd.read_csv(membership,keep_default_na=False))
    p=pilot(a)
    agents=discover(x)
    check=json.loads(Path("web/public/data/attribution.json").read_text())
    fields=[k for k in [*DRIVERS,*EXTRA.values()] if k in a]
    limited=a[a.ticker.isin(GRANTS)&a.year.between(2010,2018)]
    inputs=[ROOT/"sec_facts.csv.gz",ROOT/"cik_map.csv",membership,CACHE,*sorted(Path("innovation").glob("*.py"))]
    hashes={str(k):hashlib.sha256(k.read_bytes()).hexdigest() for k in inputs}
    result=dict(scope="Exploratory fiscal outcomes only. No return test or promotion.",promotion=False,
                provenance=hashes,new_periods=len(recovered),new_by_tag=recovered.tag.value_counts().to_dict(),
                pilot_states={k:states(limited[k]) for k in fields},annual_member_states={k:states(x[k]) for k in DRIVERS},
                innovation=analyze(x),patents=p,mechanisms=agents,forward_audit=dict(through=check["through"],
                pending=check["pending"],settled=len(check["history"]),independent=check["independent"]))
    print("PILOT",p["matched"],p["median"],len(recovered),result["new_by_tag"])
    print("AGENTS",len(agents),[r["status"] for r in agents])
    out=Path("innovation/evidence.json")
    out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
