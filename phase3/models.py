"""Development-only annual walk-forward study. No account or holdout access."""
import json
import hashlib
from scipy.stats import t as student
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from lab.discovery.panel import load_inputs, build_panel
from phase3.recovery import repair
from phase3.sectors import FILE, acquire, assign

END = pd.Timestamp("2020-01-01")
BASE = ["cash_return","margin","solvency","investment","trend","risk"]
CONTROLS = ["mom12_1","rev1m","vol60","beta"]
# Economic signs are set before scoring. Each role chooses a conditioning
# variable from a mechanism-specific menu using only earlier outcomes.
ROLES = {
    "quality": ("cash_return", ["solvency","margin"], "Debt service can absorb otherwise strong operating cash flow."),
    "investment": ("investment", ["cash_return","margin"], "Profitable issuers can fund expansion with less dilution."),
    "fragility": ("solvency", ["risk","trend"], "Balance sheet strength may matter more under market pressure.")
}


def residual(frame, values, sectors=True):
    x = frame[CONTROLS].rank(pct=True).to_numpy()
    if sectors:
        x = np.column_stack([x,pd.get_dummies(frame.sector,dtype=float)])
    else:
        x = np.column_stack([x,np.ones(len(frame))])
    y = values.rank(pct=True).to_numpy()
    return y-x@np.linalg.lstsq(x,y,rcond=None)[0]


def prepare(inp, sensitivity=False):
    from phase3.expand import expand, apply_proxy
    extension=expand(inp)
    for kind in ("insider","text"):
        frame=getattr(inp,kind,None)
        if frame is not None:
            setattr(inp,kind,frame[frame.filed<END].copy())
    for attr in ("prices","volume","closes","split_after"):
        table = getattr(inp,attr)
        setattr(inp,attr,table.loc[table.index<END].copy())
    inp.facts = inp.facts[inp.facts.filed<END].copy()
    recovery = repair(inp)
    for symbol,entry in recovery["details"].items():
        inp.cik.loc[inp.cik.ticker==symbol,"cik"]=str(entry["cik"])
    p = build_panel(inp,"2012-01-01","2019-12-31")
    p = p.loc[p.exit_date<END].sort_values(["date","ticker"]).reset_index(drop=True)
    p["sector"] = assign(p,inp.cik)
    market = inp.prices.SPY
    p["regime"] = p.date.map((market > market.rolling(200).mean()).map({True:"above",False:"below"}))
    if sensitivity:
        apply_proxy(p,inp)
    assets = p.assets.where(p.assets>0)
    p["cash_return"] = p.cfo/assets
    p["margin"] = p.operating_income/p.revenue.where(p.revenue>0)
    p["solvency"] = -p.liabilities/assets
    p["investment"] = p.capex/assets
    p["trend"],p["risk"] = p.mom12_1,p.vol60
    p = p.replace([np.inf,-np.inf],np.nan)
    sample = p.dropna(subset=BASE+CONTROLS+["sector"]).copy()
    sample = sample[sample.groupby(["date","sector"]).ticker.transform("size")>=5].copy()
    sample[BASE] = sample.groupby("date")[BASE].rank(pct=True)-.5
    coverage = dict(available=len(p),classified=int(p.sector.notna().sum()),usable=len(sample),
                    unmapped=int(p.sector.isna().sum()),unresolved=int(sample.fwd.isna().sum()))
    coverage["annual"]=extension
    coverage["proxy_rows"]=int(sample.proxy_used.sum()) if sensitivity else 0
    return sample, recovery, coverage


def split(p, year):
    if p.exit_date.max()>=END or p.exit_date.isna().any():
        raise ValueError("Unsettled or sealed outcome")
    return p[p.exit_date<pd.Timestamp(year,1,1)], p[p.date.dt.year==year]


def hypotheses(train):
    proposals={}
    for role,(driver,options,why) in ROLES.items():
        scores={}
        for other in options:
            product=train[driver]*train[other]
            stats=pd.DataFrame({"x":product,"y":train.target,"d":train.date})
            scores[other]=float(stats.groupby("d").apply(lambda g:g.x.corr(g.y)).mean())
        choice=max(options,key=lambda k:abs(scores[k]))
        proposals[role]=dict(driver=driver,condition=choice,direction=1 if scores[choice]>=0 else -1,
                             reason=why,development_ic=scores[choice])
    return proposals


def features(frame, ideas):
    x=frame[BASE].copy()
    for role,h in ideas.items():
        x[role]=h["direction"]*frame[h["driver"]]*frame[h["condition"]]
    return x


def interval(series):
    # Approximate simultaneous intervals over 6 level and 5 paired tests.
    x=np.asarray(series,dtype=float)
    if len(x)<24:
        return None
    e=x-x.mean()
    ss=e@e
    hac=ss+2*sum((1-k/5)*(e[k:]@e[:-k]) for k in range(1,5))
    half=student.ppf(1-.05/(2*11),len(x)-1)*np.sqrt(max(hac,ss)/(len(x)*(len(x)-1)))
    return [float(x.mean()-half),float(x.mean()+half)] if half>0 else None


def run(sample):
    frames=[]
    for _,g in sample.groupby("date"):
        if len(g)<50 or g.fwd.notna().mean()<.95:
            continue
        g=g.dropna(subset=["fwd"]).copy()
        g["target"]=residual(g,g.fwd)
        frames.append(g)
    p=pd.concat(frames)
    folds=[]
    metrics=[]
    for year in range(2015,2020):
        train,test=split(p,year)
        if train.date.nunique()<24 or test.date.nunique()<6:
            continue
        ideas=hypotheses(train)
        folds.append(dict(year=year,last_training_exit=str(train.exit_date.max().date()),ideas=ideas))
        x,xt=features(train,ideas),features(test,ideas)
        predictions=xt[list(ideas)].copy()
        models={"ridge":Ridge(alpha=25),"forest":RandomForestRegressor(n_estimators=80,max_depth=5,
                min_samples_leaf=60,n_jobs=2,random_state=41),
                "boosting":HistGradientBoostingRegressor(max_iter=65,max_leaf_nodes=7,
                learning_rate=.04,early_stopping=False,l2_regularization=10,random_state=41)}
        for k,model in models.items():
            cols=BASE if k=="ridge" else list(x)
            predictions[k]=model.fit(x[cols],train.target).predict(xt[cols])
        for date,g in test.groupby("date"):
            values=predictions.loc[g.index]
            for neutral in (False,True):
                z=residual(g,values,neutral)
                y=residual(g,g.fwd,neutral)
                for i,name in enumerate(values):
                    if z[:,i].std()<1e-9 or y.std()<1e-9:
                        continue
                    metrics.append(dict(date=str(date.date()),model=name,sector=neutral,
                                        regime=g.regime.iloc[0],ic=float(np.corrcoef(z[:,i],y)[0,1])))
    if len(folds)<3:
        raise ValueError("Insufficient independent calendar folds")
    m=pd.DataFrame(metrics)
    paired=m[m.sector].pivot(index="date",columns="model",values="ic")
    results=[]
    for name,g in m.groupby("model"):
        z=g[g.sector]
        def summary(rows):
            return dict(n=len(rows),mean=float(rows.ic.mean()) if len(rows) else None)
        diff=(paired[name]-paired["ridge"]).dropna()
        results.append(dict(name=name,interval=interval(z.ic),difference=float(diff.mean()),
                            paired_interval=interval(diff),raw=summary(g[~g.sector]),adjusted=summary(z),
                            above=summary(z[z.regime=="above"]),below=summary(z[z.regime=="below"])))
    return dict(folds=folds,models=results,monthly=metrics,first=min(m.date),last=max(m.date))


def record_search(journal, search):
    """Preserve the archived bytes. Only final reported mean ICs can round differently."""
    entry = json.dumps(search, sort_keys=True, allow_nan=False) + "\n"
    if not journal.exists():
        with journal.open("x") as out:
            out.write(entry)
        return search
    original = journal.read_text()
    if original == entry:
        return search
    saved, replay = json.loads(original), json.loads(entry)
    # Correlations lie in [-1, 1]. Permit at most one binary64 epsilon
    # in absolute units, without crossing zero. Keep all selection data exact.
    for old, new in zip(saved["folds"], replay["folds"], strict=True):
        a, b = old.get("mean_ic"), new.get("mean_ic")
        if (type(a) is float and type(b) is float and a * b > 0
                and abs(a - b) <= np.finfo(float).eps):
            new["mean_ic"] = a
    if json.dumps(replay, sort_keys=True, allow_nan=False) + "\n" != original:
        raise ValueError("Generation already exists with different results")
    print("Replay matched within binary64 precision. Preserving original means.")
    return saved


if __name__=="__main__":
    folder=Path("data/phase2/inputs")
    if not FILE.exists():
        raise FileNotFoundError("Use the versioned SIC snapshot")
    from phase3.context4 import investigate
    from phase3.search4 import discover
    membership=Path("data/phase2/sp500_membership.csv")
    inp=load_inputs(folder,membership,Path("data/phase2/alt"))
    sample,recovery,coverage=prepare(inp)
    context=investigate(inp,sample)
    rates=Path("data/phase3/treasury.csv")
    if not rates.exists():
        from phase3.archive4 import bounded
        bounded("https://home.treasury.gov/system/files/276/yield-curve-rates-2011-2020.csv",rates,1500000)
        treasury=pd.read_csv(rates,encoding="utf-8-sig")
        treasury.columns=treasury.columns.str.strip().str.lower()
        treasury["date"]=pd.to_datetime(treasury.date,format="mixed")
        treasury.loc[treasury.date<END,["date","2 yr","10 yr"]].sort_values("date").to_csv(rates,index=False)
    macro=investigate(inp,sample,pd.read_csv(rates))
    print("CURVE",macro,flush=True)
    generation=json.loads((folder/"manifest.json").read_text())["generated"][:10]
    search=discover(sample,int(generation.replace("-","")))
    directory=Path("research_search")
    directory.mkdir(exist_ok=True)
    generation+="-"+hashlib.sha256(Path("phase3/recovery.py").read_bytes()).hexdigest()[:10]
    journal=directory/(generation+".json")
    search = record_search(journal, search)
    lite={**search,"folds":[{k:v for k,v in row.items() if k!="trials"} for row in search["folds"]]}
    extra,_,wide=prepare(load_inputs(folder,membership),sensitivity=True)
    sensitivity=dict(coverage=wide,models=run(extra)["models"] if wide["proxy_rows"] else [])
    print("EXTENSION",coverage,wide,context,search["attempts"],flush=True)
    files=[rates,*sorted(Path("data/phase2/alt").glob("*.*")),Path("phase3/expand.py"),Path("phase3/context4.py"),Path("phase3/search4.py"),Path("lab/discovery/altdata.py"),FILE,Path("data/phase2/sp500_membership.csv"),Path(__file__),Path("phase3/recovery.py"),
           Path("phase3/sectors.py"),Path("lab/discovery/panel.py"),folder/"prices.csv.gz",folder/"sec_facts.csv.gz",
           folder/"cik_map.csv",folder/"manifest.json"]
    hashes={str(file.relative_to(Path.cwd()) if file.is_absolute() else file):
            hashlib.sha256(file.read_bytes()).hexdigest() for file in files}
    report=dict(generation=generation,search=lite,macro=macro,context=context,sensitivity=sensitivity,digests=hashes,**run(sample),recovery=recovery,coverage=coverage,
                inputs=json.loads((folder/"manifest.json").read_text())["generated"],
                status="Exploratory only",promotion=False)
    print("PHASE3",coverage,recovery["recovered"],recovery["missing"],report["models"])
    Path("web/public/data/intelligence.json").write_text(json.dumps(report,sort_keys=True,allow_nan=False)+"\n")


