"""Induce falsifiable operating hypotheses from earlier company-year transitions."""
import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeRegressor

# Agents can discover paths across arbitrary combinations, thresholds and directions.
DRIVERS=["rnd","capex","cfo","gross_profit","operating_income","net_income","buybacks","dividends"]
TARGETS=["growth","margin_change","cash_change"]


def rules(model, names):
    tree=model.tree_
    def walk(i,terms):
        if tree.children_left[i]==-1:
            yield terms
            return
        term=(names[tree.feature[i]],float(tree.threshold[i]))
        for op,j in [("<=",tree.children_left[i]),(">",tree.children_right[i])]:
            yield from walk(j,terms+[(term[0],op,term[1])])
    return list(walk(0,[]))


def contrast(frame,conditions,target):
    good=pd.Series(True,index=frame.index)
    for k,op,v in conditions:
        good &= frame[k].le(v) if op=="<=" else frame[k].gt(v)
    effects=[]
    for _,g in frame.groupby("year"):
        sel=good.loc[g.index]
        if min(sel.sum(),(~sel).sum())>=10:
            effects.append(float(g.loc[sel,target].mean()-g.loc[~sel,target].mean()))
    return dict(years=len(effects),matches=int(good.sum()),mean=float(np.mean(effects)) if effects else None)


def discover(panel):
    candidates=[]
    for target in TARGETS:
        p=panel.copy()
        for k in DRIVERS:
            # An absent filing is never coded as zero expenditure.
            p[k]=p.groupby("year")[k].rank(pct=True)
        p=p.dropna(subset=[target]).copy()
        p[target]=p.groupby("year")[target].rank(pct=True)
        train=p[p.year<=2014].copy()
        inputs=[k for k in DRIVERS if train[k].count()>=100]
        if len(inputs)<2 or len(train)<200:
            continue
        # Missing rows can guide tree routing but every emitted path is
        # re-estimated on companies with all tested fields reported.
        tree=DecisionTreeRegressor(max_depth=3,min_samples_leaf=60,random_state=39)
        tree.fit(train[inputs],train[target])
        for conditions in rules(tree,inputs):
            required=sorted({k for k,_,_ in conditions})
            if len(required)<2:
                continue
            eligible=p.dropna(subset=required)
            fit=contrast(eligible[eligible.year<=2014],conditions,target)
            if fit["years"]<3 or not fit["mean"]:
                continue
            trigger=" and ".join(f"{k} revenue share rank {op} {v:.3f}" for k,op,v in conditions)
            direction="higher" if fit["mean"]>0 else "lower"
            candidates.append(dict(target=target,terms=conditions,training=fit,
                hypothesis=f"If {trigger}, next-year {target} should rank {direction} than peers.",
                later=contrast(eligible[eligible.year>=2016],conditions,target)))
    for row in candidates:
        later=row["later"]
        row["status"]=("insufficient" if later["years"]<2 else
                       "same direction" if later["mean"]*row["training"]["mean"]>0 else "contradicted")
    return candidates
