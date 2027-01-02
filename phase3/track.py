"""Read-only verification and attribution for the frozen study."""
import json
import hashlib
from pathlib import Path
import pandas as pd
import numpy as np

FIRST = "9d9f420a8550748d4a9674f760392fa1ecac45442944185b571f390cae879e86"
LOCK = "c7fcc3302ded0f234d5a8bb5d1653369b01b5c04bb68568ed7dc11e7f8383436"
DEST = Path("web/public/data/attribution.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def errors(pred, signal, outcome):
    from lab.study import standardized, CONTROLS
    x = pd.DataFrame.from_dict(pred["panel"],orient="index")
    observed = x.join(pd.Series(outcome["returns"],name="outcome")).dropna()
    if len(observed)<.95*len(x) or not np.isfinite(observed.to_numpy()).all():
        raise ValueError("Incomplete labels")
    controls = pd.DataFrame.from_dict(signal["features"],orient="index").loc[observed.index,CONTROLS]
    r = standardized(observed,controls)
    y = r.pop("outcome")
    loss = r.sub(y,axis=0).pow(2)
    for name,value in loss.mean().items():
        if not np.isclose(value,outcome["loss"][name],rtol=1e-9,atol=1e-12):
            raise ValueError("Recorded loss differs from rebuild")
    buckets = pd.qcut(controls.vol.rank(method="average"),3,labels=False,duplicates="drop")
    return dict(names=len(y),missing=len(x)-len(y),mse=loss.mean().to_dict(),
                hit=r.mul(y,axis=0).gt(0).mean().to_dict(),
                volatility={str(i):g.mean().to_dict() for i,g in loss.groupby(buckets)},
                worst=loss.adaptive.nlargest(5).to_dict())


def check(prior, current):
    for date,row in prior.items():
        if date not in current or any(current[date].get(k)!=v for k,v in row.items() if v is not None):
            raise ValueError("Prior evidence was changed or removed")


def build():
    from lab.study import lock, ROOT, SOURCE, PUBLIC
    if lock()!=LOCK:
        raise ValueError("Frozen protocol drift")
    old=json.loads(DEST.read_text()) if DEST.exists() else {}
    study=json.loads(PUBLIC.read_text())
    chain={}
    history=[]
    previous=None
    for path in sorted((ROOT/"forecasts").glob("*.json")):
        d=path.stem
        h=digest(path)
        p=json.loads(path.read_text())
        source=SOURCE/path.name
        if (p["parent"]!=previous or p["as_of"]!=d or p["lock"]!=LOCK or
                digest(source)!=p["source"] or (previous is None and h!=FIRST)):
            raise ValueError("Forecast chain failed")
        previous=h
        out=ROOT/"outcomes"/path.name
        chain[d]=dict(prediction=h,source=p["source"],outcome=digest(out) if out.exists() else None)
        if not out.exists():
            continue
        row=json.loads(out.read_text())
        stamp=pd.Timestamp(p["recorded_at"])
        if (row["forecast"]!=h or row["as_of"]!=d or not d<row["entry"]<row["end"]<=row["recorded"]<=study["date"]
                or stamp.tzinfo is None or stamp>=pd.Timestamp(row["entry"],tz="America/New_York")+pd.Timedelta(hours=9)):
            raise ValueError("Invalid settlement")
        history.append(dict(date=d,end=row["end"],test=p["test"],**errors(p,json.loads(source.read_text()),row)))
    check(old.get("chain",{}),chain)
    if (previous!=study["hash"] or len(chain)!=study["forecasts"] or len(history)!=study["settled"]
            or len(history)!=len(list((ROOT/"outcomes").glob("*.json")))):
        raise ValueError("Study checkpoint mismatch")
    recent=pd.DataFrame([r["mse"] for r in history[-63:]])
    report=dict(chain=chain,history=history,through=study["date"],pending=len(chain)-len(history),
                trailing=recent.mean().to_dict(),independent=study["validation"]["n"],
                required=study["validation"]["required"],promotion=False)
    return report


def publish(folder, verified, dest):
    """Accept the exact rebuilt report or supersede an older verified prefix."""
    candidate = folder / "attribution.json"
    if candidate.is_symlink() or not candidate.is_file():
        raise ValueError("Missing attribution artifact")
    incoming = json.loads(candidate.read_text())
    if incoming != verified:
        if incoming["through"] >= verified["through"]:
            raise ValueError("Artifact differs from the verified study")
        # Main advanced between computation and publication. Only accept a
        # prior prefix and use the independent rebuild from this checkout.
        prior = incoming["chain"]
        if not prior or sorted(prior) != sorted(verified["chain"])[:len(prior)] or max(prior) != incoming["through"]:
            raise ValueError("Stale artifact is not a prefix")
        check(prior, verified["chain"])
        print("Study advanced. Using the newly verified checkout.")
    check(json.loads(dest.read_text())["chain"], verified["chain"])
    payload = json.dumps(verified, sort_keys=True, allow_nan=False, indent=2) + "\n"
    if dest.read_text() != payload:
        temp = dest.with_suffix(".tmp")
        temp.write_text(payload)
        temp.replace(dest)


def main():
    from sys import argv
    from scripts.check_forward_record import check as reconcile

    report = build()
    reconcile(Path("."), report["through"])
    if len(argv) > 1:
        publish(Path(argv[1]), report, DEST)
    else:
        DEST.write_text(json.dumps(report, sort_keys=True, allow_nan=False, indent=2) + "\n")
    print("VERIFIED",report["through"],len(chain),len(history))


if __name__=="__main__":
    main()
