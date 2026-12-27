"""Rebuild research memory from immutable discovery trials only.

The registry is the source of persistence. A proposal sees a snapshot of
completed trials before registration. Failures use the gates applied at the
time, without reranking old trials or claiming independent evidence from
related signals. A composite contributes once to each constituent's history.
"""
from collections import Counter, defaultdict
from math import isfinite
from statistics import median


def _number(value):
    return float(value) if value is not None and isfinite(value) else None


def _median(rows, key):
    values = [row[key] for row in rows if row[key] is not None]
    return round(median(values), 6) if values else None


def _metrics(spec):
    if spec.get("metric"):
        return [spec["metric"]]
    return sorted({m for m, _ in spec.get("parts", spec.get("pool", []))})


def _summary(rows):
    failed = Counter(name for r in rows for name in r["failed"])
    assessed = Counter(name for r in rows for name in r["assessed"])

    def passed(*names):
        return sum(all(n in r["assessed"] and n not in r["failed"] for n in names)
                   for r in rows)

    return dict(
        tested=len(rows), survived=sum(r["survived"] for r in rows),
        median_t=_median(rows, "t"), median_factor_t=_median(rows, "factor_t"),
        median_coverage=_median(rows, "coverage"),
        median_t_loss=_median(rows, "factor_t_loss"),
        coverage_pass=passed("coverage"), factor_pass=passed("factor_controls"),
        stable_pass=passed("leave_one_year_out"), placebo_pass=passed("placebo"),
        cost_pass=passed("costs_25bps", "costs_50bps"),
        cost_assessed=sum({"costs_25bps", "costs_50bps"} <= set(r["assessed"]) for r in rows),
        failures=dict(sorted(failed.items())), assessed=dict(sorted(assessed.items())),
    )


# A trial may consume multiple input sources. Count each source once per
# finished hypothesis, excluding benchmark prices, target returns and gates.
PRICE_FEATURES = {"stress_resilience", "lottery_avoidance", "volume_pressure", "liquidity_recovery"}
MARKET_SCALED = {"book_to_market", "sales_to_price", "earnings_yield", "fcf_yield",
                 "fundamental_momentum_divergence", "shareholder_yield", "common_distribution",
                 "industry_rd_value", "industry_gross_yield", "industry_cash_yield",
                 "reported_payout_yield", "insider_net", "insider_buying"}


def source_usage(trials, registry):
    groups = {k: [] for k in ("financials", "prices", "insider", "filing_language", "estimate_revisions")}
    specs = {h["id"]: h["spec"] for h in registry}
    for hid, row in trials.items():
        used = set()
        spec = specs[hid]
        if spec.get("kind") == "ml" or spec.get("operator") in ("rotation", "residual") or spec.get("neutralize"):
            used.add("prices")
        for metric in row["metrics"]:
            if metric.startswith("insider_"):
                used.add("insider")
            elif metric.startswith("filing_"):
                used.add("filing_language")
            elif metric.startswith("estimate_"):
                used.add("estimate_revisions")
            elif metric not in PRICE_FEATURES:
                used.add("financials")
            if metric in MARKET_SCALED | PRICE_FEATURES:
                used.add("prices")
        for key in used:
            groups[key].append(row)
    return {key: dict(last_generation=max((r["generation"] for r in rows), default=None),
                      **_summary(rows)) for key, rows in groups.items()}


def build_memory(registry, results):
    """Count each completed ID once. Unknown results and pending trials never train agents."""
    registry = list(registry)
    generations, metrics, agents = defaultdict(list), defaultdict(list), defaultdict(list)
    trials, seen = {}, set()
    for h in registry:
        key = h["id"]
        if key in seen:
            raise ValueError(f"Duplicate trial in registry: {key}")
        seen.add(key)
        result = results.get(key)
        if not result:
            continue
        checks = {a["name"]: a for a in result.get("attacks", ())}
        failed = set(result.get("failed", ()))
        failed.update(name for name, a in checks.items() if not a.get("passed", False))

        def value(name):
            return _number(checks.get(name, {}).get("value"))

        raw, controlled = _number(result.get("t")), value("factor_controls")
        loss = round(raw - controlled, 6) if raw is not None and controlled is not None else None
        row = dict(generation=h["generation"], role=h.get("role", "Unassigned"),
                   metrics=_metrics(h["spec"]), t=raw, factor_t=controlled, factor_t_loss=loss,
                   coverage=_number(result.get("coverage")), placebo_p=value("placebo"),
                   worst_year_t=value("leave_one_year_out"),
                   cost25_t=value("costs_25bps"), cost50_t=value("costs_50bps"),
                   survived=bool(result.get("survived") and checks and not failed),
                   failed=sorted(failed), assessed=sorted(set(checks) | failed))
        trials[key] = row
        generations[row["generation"]].append(row)
        agents[row["role"]].append(row)
        for metric in row["metrics"]:
            metrics[metric].append(row)
    total = _summary(list(trials.values()))
    return dict(version=1, completed=len(trials), pending=len(seen)-len(trials),
                failures=total["failures"],
                generations=[dict(generation=k, **_summary(v)) for k,v in sorted(generations.items())],
                agents={k: _summary(v) for k,v in sorted(agents.items())},
                metrics={k: _summary(v) for k,v in sorted(metrics.items())},
                sources=source_usage(trials, registry), trials=trials)
