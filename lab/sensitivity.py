"""Supplemental sensitivity check. It can only withhold a registered finding."""
import numpy as np

from lab import study
from lab.ledger import load
from lab.validation import REQUIRED, _critical
from src.forward_paper import atomic_json_dump


def envelope(values, critical):
    """Enclose every stationary Gaussian AR(1) GLS mean interval, |rho| <= .60.

    For known rho the whitened regression uses an exact t(n-1) pivot.
    Bound each .01-wide cell analytically, rather than testing just grid points.
    """
    x = np.asarray(values, float)
    if x.ndim != 1 or x.size < 3 or not np.isfinite(x).all():
        raise ValueError("Invalid sensitivity sample")
    n = x.size
    r = np.linspace(-.6, .6, 121)
    denom = 2 + (n-2)*(1-r)
    # Endpoints of the GLS weighted mean bound its fractional linear path.
    center = (x[0]+x[-1]+(1-r)*x[1:-1].sum()) / denom
    z = x - x.mean()
    # A fixed ordinary mean upper-bounds fitted GLS residual SSE. This
    # quadratic in rho is convex so its maximum is at a cell endpoint.
    sse = z@z - 2*r*(z[1:]@z[:-1]) + r*r*(z[1:-1]@z[1:-1])
    # Precision of the mean decreases monotonically on this interval.
    precision = ((1-r)*denom)[1:]
    radius = critical*np.sqrt(np.maximum(sse[:-1],sse[1:]).clip(min=0)/((n-1)*precision))
    lo = np.minimum(center[:-1],center[1:])-radius
    hi = np.maximum(center[:-1],center[1:])+radius
    return float(lo.min()), float(hi.max())


def guard(values, decision, critical):
    lower, upper = envelope(values, critical)
    supported = ((decision=="positive" and lower>0) or (decision=="negative" and upper<0))
    return dict(lower=lower, upper=upper, decision=decision if supported else "inconclusive")


def review():
    """Read the terminal sample independently. Leave the original verdict intact."""
    if not study.PUBLIC.exists():
        return
    summary = load(study.PUBLIC)
    test = summary["validation"]
    if test["status"] != "complete" or "sensitivity" in summary:
        return
    series = []
    for file in sorted((study.ROOT/"forecasts").glob("*.json")):
        forecast = load(file)
        if not forecast["test"]:
            continue
        observed = load(study.ROOT/"outcomes"/file.name)
        _, effects = study.measure(forecast, load(study.SOURCE/file.name), observed["returns"])
        series.append(effects)
        if len(series) == REQUIRED:
            break
    if len(series)!=REQUIRED:
        raise ValueError("Incomplete sensitivity sample")
    checked = {}
    for name in study.FAMILY:
        values = [row[name] for row in series]
        original = test["results"][name]
        if not np.isclose(np.mean(values), original["mean"], atol=1e-12, rtol=0):
            raise ValueError("Validation sample mismatch")
        checked[name] = guard(values, original["decision"], _critical(len(study.FAMILY)))
    atomic_json_dump(dict(summary, sensitivity=checked), study.PUBLIC)
