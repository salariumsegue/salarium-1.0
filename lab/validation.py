"""One terminal test of a frozen family of paired rank-IC improvements.

No fitting, ranking, hypothesis selection or promotion occurs here. The caller
must lock the family and cohort schedule before the first forecast and supply
every scheduled outcome in order, including poor outcomes. No optional stopping.
The fixed-sample HAC intervals are approximate under weak serial dependence.
"""

from collections.abc import Mapping
from datetime import date
from itertools import islice
from math import atan2, cos, isfinite, pi, sin, sqrt
from numbers import Real

import numpy as np

REQUIRED = 36
ALPHA = 0.05
LAGS = 3
HORIZON = 20


def _critical(family_size):
    """Two-sided Bonferroni t critical value for the fixed 35 df reference.

    Substituting x = sqrt(df) * cot(theta) in the t density reduces the tail
    integral to sin(theta) ** (df - 1). The exponent is even for 35 df.
    """
    df = REQUIRED - 1

    def integral(theta):
        value = theta
        for k in range(2, df, 2):
            value = ((k - 1) * value - sin(theta) ** (k - 1) * cos(theta)) / k
        return value

    target = integral(pi / 2) * ALPHA / family_size
    lo, hi = 0., 1.
    while integral(atan2(sqrt(df), hi)) > target:
        hi *= 2
    for _ in range(60):
        x = (lo + hi) / 2
        if integral(atan2(sqrt(df), x)) > target:
            lo = x
        else:
            hi = x
    return hi


def _estimate(values, critical):
    mean = float(values.mean())
    errors = values - mean
    ss = float(errors @ errors)
    # Bartlett HAC, with the ordinary sample-mean variance as a floor.
    weighted = ss + 2 * sum(
        (1 - k / (LAGS + 1)) * float(errors[k:] @ errors[:-k])
        for k in range(1, LAGS + 1)
    )
    se = sqrt(max(weighted, ss) / (REQUIRED * (REQUIRED - 1)))
    result = dict(mean=mean, lower=None, upper=None, decision="inconclusive")
    if se <= 1e-12:
        return result
    lower, upper = mean - critical * se, mean + critical * se
    result.update(lower=lower, upper=upper)
    if lower > 0:
        result["decision"] = "positive"
    elif upper < 0:
        result["decision"] = "negative"
    return result


def _day(value):
    if not isinstance(value, str):
        raise ValueError("Expected an ISO date string")
    day = date.fromisoformat(value)
    if day.isoformat() != value or day.weekday() > 4:
        raise ValueError("Expected a weekday in YYYY-MM-DD format")
    return day


def validate(rows, hypotheses, *, sessions=None):
    """Use only the first 36 disjoint cohorts. Hold back all interim estimates.

    Each effects value must be a candidate minus baseline rank correlation on
    the same names and outcomes. When no exchange calendar is supplied, exact
    session offsets must already have been checked by the outcome resolver.
    """
    if isinstance(hypotheses, str):
        raise ValueError("Supply a sequence of hypothesis IDs")
    names = list(hypotheses)
    if (not names or any(not isinstance(k, str) or not k.strip() for k in names)
            or len(set(names)) != len(names)):
        raise ValueError("Expected unique, nonempty hypothesis IDs")
    positions = None
    if sessions is not None:
        calendar = [_day(d) for d in sessions]
        if not calendar or calendar != sorted(set(calendar)):
            raise ValueError("Invalid exchange calendar")
        positions = {d: i for i, d in enumerate(calendar)}
    samples = []
    previous_signal = previous_end = None
    for row in islice(rows, REQUIRED):
        if not isinstance(row, Mapping):
            raise ValueError("Invalid cohort")
        signal, entry, end = (_day(row.get(k)) for k in ("as_of", "entry", "end"))
        if not signal < entry < end:
            raise ValueError("Invalid signal, execution or outcome date")
        if previous_end and (entry < previous_end or signal <= previous_signal):
            raise ValueError("Unordered or overlapping cohorts")
        if positions is not None:
            if (any(d not in positions for d in (signal, entry, end))
                    or positions[entry] != positions[signal] + 1
                    or positions[end] != positions[entry] + HORIZON):
                raise ValueError("Unexpected exchange session offsets")
        elif np.busday_count(entry, end) < HORIZON:
            raise ValueError("Outcome interval is too short")
        previous_signal, previous_end = signal, end
        effects = row.get("effects")
        if not isinstance(effects, Mapping) or effects.keys() != set(names):
            raise ValueError("Changed or incomplete hypothesis family")
        for value in effects.values():
            if (isinstance(value, bool) or not isinstance(value, Real)
                    or not isfinite(value) or abs(value) > 2):
                raise ValueError("Invalid paired rank IC difference")
        samples.append([effects[k] for k in names])
    summary = dict(status="collecting", n=len(samples), required=REQUIRED,
                   family_size=len(names), hypotheses=names, alpha=ALPHA,
                   method="Two-sided Bonferroni, Bartlett HAC(3), t(35) reference",
                   results={}, promotion_allowed=False)
    if len(samples) == REQUIRED:
        critical = _critical(len(names))
        summary.update(status="complete", critical=critical, results={
            k: _estimate(values, critical)
            for k, values in zip(names, np.asarray(samples, dtype=float).T)
        })
    return summary
