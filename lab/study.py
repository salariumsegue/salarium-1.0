"""Prospective, research-only score experiment. No orders or promotion path."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from lab.fundamentals import quality
from lab.ledger import load, save, sha
from lab.validation import validate, REQUIRED
from src.forward_paper import atomic_json_dump

ROOT = Path("study_ledger/v2")
SOURCE = Path("research_ledger/signals")
PUBLIC = Path("web/public/data/study.json")
EXPERTS = ["expanding", "rolling", "online", "quality"]
FAMILY = ["machine", "quality", "adaptive", "adaptive_minus_equal", "adaptive_minus_core"]
CONTROLS = ["beta", "momentum", "trend", "vol"]
MIN_NAMES = 150


def lock():
    files = ["study.py", "validation.py", "learning.py", "fundamentals.py",
             "ledger.py", "seed.json", "sec_seed.json", "protocol-v2.md"]
    digests = {f: sha(Path(__file__).with_name(f)) for f in files}
    return hashlib.sha256(json.dumps(digests, sort_keys=True).encode()).hexdigest()


def allocation(history, today):
    """Last 63 resolved dates, not last 63 predictions. Same-day labels excluded."""
    past = sorted((r for r in history if r["recorded"] < today and r["end"] < today),
                  key=lambda r:r["as_of"])[-63:]
    if not past:
        return dict.fromkeys(EXPERTS, .25), 0
    losses = np.array([[r["loss"][k] for k in EXPERTS] for r in past])
    if not np.isfinite(losses).all():
        raise ValueError("Invalid forecast error")
    # Half the total allocation stays uniform. No single expert can take over.
    avg = np.average(losses, axis=0, weights=.5**(np.arange(len(past))[::-1]/21))
    relative = np.exp(-4*(avg-avg.min()))
    return dict(zip(EXPERTS, (.125+.5*relative/relative.sum()).tolist())), len(past)


def propose(signal, facts, weights):
    scores = pd.DataFrame.from_dict(signal["scores"], orient="index")
    scores["quality"] = pd.Series(facts["scores"])
    common = scores[EXPERTS+["core"]].replace([np.inf,-np.inf], np.nan).dropna().sort_index()
    if len(common) < MIN_NAMES:
        raise ValueError("Insufficient common market and 10-K coverage")
    ranks = common.rank(pct=True)
    ranks["machine"] = ranks[EXPERTS[:3]].mean(axis=1)
    ranks["equal"] = ranks[EXPERTS].mean(axis=1)
    ranks["adaptive"] = ranks[EXPERTS] @ pd.Series(weights)
    return ranks


def standardized(frame, controls):
    """Project ranks of both predictions and returns off identical controls."""
    z = np.column_stack([np.ones(len(frame)), controls.rank(pct=True).to_numpy()])
    x = frame.rank(pct=True).to_numpy()
    errors = x - z @ np.linalg.lstsq(z, x, rcond=None)[0]
    scale = np.sqrt(np.mean(errors**2, axis=0))
    if not np.isfinite(scale).all() or min(scale) < 1e-10:
        raise ValueError("Degenerate rank sample")
    return pd.DataFrame(errors/scale, index=frame.index, columns=frame.columns)


def measure(prediction, signal, returns):
    scores = pd.DataFrame.from_dict(prediction["panel"], orient="index")
    x = scores.join(pd.Series(returns, name="outcome"), how="left").dropna()
    if len(x) < .95*len(scores):
        raise ValueError("Unresolved cohort, fewer than 95% of returns available")
    controls = pd.DataFrame.from_dict(signal["features"], orient="index").loc[x.index, CONTROLS]
    resid = standardized(x, controls)
    y = resid.pop("outcome")
    loss = resid.sub(y, axis=0).pow(2).mean().to_dict()
    ic = resid.mul(y, axis=0).mean().to_dict()
    effects = {k:ic[k] for k in FAMILY[:3]}
    effects.update(adaptive_minus_equal=ic["adaptive"]-ic["equal"],
                   adaptive_minus_core=ic["adaptive"]-ic["core"])
    return loss, effects


def settle(prediction, prices):
    pos = prices.index.get_loc(pd.Timestamp(prediction["as_of"]))
    if pos+21 >= len(prices):
        return None
    entry, end = prices.index[pos+1], prices.index[pos+21]
    stamp = pd.Timestamp(prediction["recorded_at"])
    if stamp.tzinfo is None or stamp >= entry.tz_localize("America/New_York") + pd.Timedelta(hours=9):
        raise ValueError("Prediction not frozen before entry")
    bars = prices.iloc[[pos+1,pos+21]].reindex(columns=prediction["panel"].keys())
    bars = bars.where((bars > 0) & np.isfinite(bars))
    returns = (bars.iloc[-1]/bars.iloc[0]-1).dropna().to_dict()
    return dict(as_of=prediction["as_of"], entry=str(entry.date()), end=str(end.date()),
                recorded=str(prices.index[-1].date()), returns=returns)


def outcome_hash(directory, n):
    return hashlib.sha256("".join(sha(p) for p in sorted(directory.glob("*.json"))[:n]).encode()).hexdigest()


def study(prices, now):
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("Invalid market calendar")
    dates = prices.index.strftime("%Y-%m-%d").tolist()
    today = dates[-1]
    source = SOURCE/f"{today}.json"
    if not source.exists():
        print("No current dated prediction, study unchanged")
        return
    fingerprint = lock()
    forecasts = ROOT/"forecasts"
    outcomes = ROOT/"outcomes"
    latest = forecasts/source.name
    signal = load(source)
    history, selected = [], []
    last_test = None
    count = 0
    prior = None
    files = sorted(forecasts.glob("*.json"))
    if files and files[-1].stem > today:
        raise ValueError("Regressing study date")
    for path in files:
        pred = load(path)
        raw = SOURCE/path.name
        if (pred["as_of"] != path.stem or pred["lock"] != fingerprint
                or pred["source"] != sha(raw) or pred["parent"] != prior
                or pred["model"] != signal["model"]):
            raise ValueError("Forecast, source, model or protocol drift")
        prior = sha(path)
        if pred["test"]:
            count += 1
            last_test = pred["as_of"]
        out = outcomes/path.name
        if not out.exists():
            row = settle(pred, prices)
            if row is None:
                continue
            loss, _ = measure(pred, load(raw), row["returns"])
            save(out, dict(**row, loss=loss, forecast=prior))
        row = load(out)
        if row["forecast"] != prior or row["as_of"] != path.stem:
            raise ValueError("Forecast and outcome mismatch")
        if not path.stem < row["entry"] < row["end"] <= row["recorded"] <= today:
            raise ValueError("Invalid outcome timestamp")
        history.append(row)
        if pred["test"] and len(selected) < REQUIRED:
            # Recompute directly from dated forecasts and raw total returns.
            _, effects = measure(pred, load(raw), row["returns"])
            selected.append(dict(as_of=row["as_of"], entry=row["entry"], end=row["end"], effects=effects))
    decision = validate(selected, FAMILY)
    prior_report = load(PUBLIC) if PUBLIC.exists() else None
    if prior_report and (prior_report["forecasts"] > len(files) or
                         prior_report["settled"] > len(history) or
                         prior_report["hash"] != prior):
        raise ValueError("Prior study checkpoint missing or altered")
    if prior_report and prior_report["outcome_hash"] != outcome_hash(outcomes, prior_report["settled"]):
        raise ValueError("A previously captured outcome changed")
    if latest.exists():
        print("Study already recorded", today)
        return
    if (now.date()-prices.index[-1].date()).days > 3 or (today != str(now.date()) and now.weekday()<5 and now.hour>=9):
        print("Stale signal, study paused")
        return
    facts = quality(signal["scores"], today)
    weights, window = allocation(history, today)
    panel = propose(signal, facts, weights)
    test = count<REQUIRED and (not last_test or dates.index(today)-dates.index(last_test)>=20)
    pred = dict(as_of=today, recorded_at=now.isoformat(), model=signal["model"], source=sha(source),
                lock=fingerprint, parent=prior, test=test, window=window, weights=weights,
                evidence=facts["evidence"], panel=panel.to_dict("index"))
    save(latest, pred)
    report = dict(date=today, recorded_at=pred["recorded_at"], lock=fingerprint, hash=sha(latest),
                  coverage=len(panel), eligible=len(signal["scores"]), filings=facts["status"],
                  latest_filed=max(e["filed"] for e in facts["evidence"].values()),
                  forecasts=len(files)+1, settled=len(history), outcome_hash=outcome_hash(outcomes, len(history)), weights=weights, window=window,
                  latest_loss=history[-1]["loss"] if history else None,
                  validation=decision, test=test, promotion_allowed=False)
    atomic_json_dump(report, PUBLIC)
    print("STUDY", today, len(panel), len(history), decision["n"], flush=True)
