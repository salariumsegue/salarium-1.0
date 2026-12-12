"""Bounded research agents. Mutations are feature masks, never executable source."""
from hashlib import sha256
import json


import numpy as np


from lab.learning import FEATURES, design


def mutate(parent, used, limit=4):
    """Enumerate unseen one-feature mutations of the highest-scoring parent."""
    children = []
    for feature in FEATURES:
        mask = sorted(set(parent) ^ {feature})
        if mask and tuple(mask) not in used:
            children.append(mask)
        if len(children) == limit:
            break
    return children


def search(history, previous=None):
    """One generation. Rank candidates only on a trailing, purged development split."""
    prior = list((previous or {}).get("trials", []))
    if len(history) < 50:
        return dict(trials=prior, status="insufficient labels")
    used = {tuple(t["mask"]) for t in prior}
    fit, test = history[:-29], history[-26:]
    xx = sum(np.asarray(h[1]) for h in fit)
    best = sorted(prior, key=lambda t:-t["score"])
    parents = [(t["mask"], t["id"]) for t in best] + [(["reversal","rsi14"],"seed")]
    for mask, parent_id in parents:
        variants = mutate(mask, used)
        if variants:
            break
    for child in variants:
        columns = [FEATURES.index(f) for f in child]
        block = xx[np.ix_(columns, columns)]
        w = np.linalg.solve(block + np.eye(len(child))*(.1*block.trace()/len(child)+1e-8),
                            xx[columns,-1])
        gains = []
        for _, matrix in test:
            a = np.asarray(matrix)
            gains.append(float(2*w@a[columns,-1]-w@a[np.ix_(columns,columns)]@w))
        prior.append(dict(id=f"M{len(prior)+1:04}", parent=parent_id, mask=child,
                          score=float(np.mean(gains)), end=test[-1][0],
                          reason="development only" if np.mean(gains)>0 else "no error reduction"))
    return dict(trials=prior, status="research only", generated=len(variants))


def review(scores, features, prices, evaluated, generation, evidence):
    top = scores.ensemble.nlargest(20).index
    market = prices.SPY.dropna()
    returns = prices[top].pct_change(fill_method=None).tail(60)
    corr = returns.corr().to_numpy()
    rho = float(np.nanmean(corr[np.triu_indices(len(top), 1)]))
    paired = [e["ic"]["ensemble"] for e in evaluated]
    trials = generation["trials"]
    best = max(trials, key=lambda t:t["score"], default=None)
    # Multiple testing and overlapping labels prevent promotion by construction.
    blocks = ["fixed universe", "no independent confirmation", "manual review required"]
    if len(paired)<252:
        blocks.append("fewer than 252 matured cross-sections")
    facts = [t for t in top if t in evidence]
    balance = (f"Median liabilities/assets {np.median([evidence[t][1] for t in facts]):.1%}."
               if facts else "No usable observations.")
    return {
        "Director": f"{len(trials)} feature sets tested. No changes to Core.",
        "Quant": (f"{best['id']} leads the development search. Parent {best['parent']}. "
                  + ", ".join(best["mask"])) if best else "Waiting for labels.",
        "Fundamentals": f"{len(facts)} of 20 candidates have dated SEC evidence in the archived panel. {balance} Archived data only.",
        "Macro": f"SPY trailing 60-session change {market.iloc[-1]/market.iloc[-61]-1:.1%}. Cross-sectional median beta {features.beta.median():.2f}.",
        "Risk": f"Mean pairwise correlation {rho:.2f}. Twenty equal positions at 5% target each.",
        "Reviewer": "Blocked by " + ", ".join(blocks) + ".",
        "Archivist": f"{len(evaluated)} resolved cohorts. Feature search fingerprint " +
                     sha256(json.dumps(trials,sort_keys=True).encode()).hexdigest()[:12] + ".",
    }


def candidate(frame, history, generation):
    champion = max(generation["trials"], key=lambda t:t["score"])
    cols = [FEATURES.index(f) for f in champion["mask"]]
    matrix = sum(np.asarray(m) for _,m in history)
    a = matrix[np.ix_(cols,cols)]
    coefficients = np.linalg.solve(a+np.eye(len(cols))*(.1*a.trace()/len(cols)+1e-8), matrix[cols,-1])
    return design(frame)[1][:,cols] @ coefficients
