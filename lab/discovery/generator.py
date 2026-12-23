"""Hypothesis generation with programmatic research roles.

Roles are deterministic functions, not language models: the director sets the
budget, the fundamental analyst proposes untested metrics by stated priority,
the quant researcher mutates near misses, and the archivist refuses duplicates.
Mutations use only discovery-window evidence and the reasons the adversary gave.
Holdout results never reach this module.
"""
from __future__ import annotations

from lab.discovery.signals import CONTROLS, METRICS, spec_id

NAMED = [  # The five Phase 2 strategies, registered first.
    ("Earnings acceleration", dict(kind="single", metric="earnings_acceleration", sign=1),
     "Operating improvements that are speeding up may not be priced yet."),
    ("Accrual anomaly", dict(kind="single", metric="accruals", sign=-1),
     "Earnings far above operating cash flow tend to reverse; cash-backed earnings persist."),
    ("Capital allocation efficiency", dict(kind="single", metric="incremental_roic", sign=1),
     "Firms earning more on each new dollar of capital should compound value."),
    ("Fundamental-momentum divergence", dict(kind="single", metric="fundamental_momentum_divergence", sign=1),
     "Improving businesses whose shares have lagged may be mispriced."),
    ("Regime-dependent factor allocation",
     dict(kind="timing", lookback=12, pool=[[m, METRICS[m].prior] for m in
          ("roa", "gross_profitability", "accruals", "earnings_yield", "book_to_market",
           "asset_growth", "fcf_yield", "leverage")]),
     "Factor payoffs vary by regime; weight each by its recently settled information coefficient."),
]
# Data families added 2026-12-13, after generation 3. Proposed before older metrics.
NEW_FAMILIES = ["insider_buying", "insider_breadth", "insider_net", "filing_similarity", "filing_length_change"]
EXPLORE_ORDER = NEW_FAMILIES + ["cash_profitability", "fcf_yield", "gross_profitability", "operating_profitability",
                 "roa_change", "margin_change", "earnings_growth", "asset_growth", "shareholder_yield",
                 "asset_turnover", "turnover_change", "revenue_growth", "earnings_yield", "book_to_market",
                 "sales_to_price", "capex_intensity", "leverage", "liquidity", "cash_to_assets",
                 "rnd_intensity", "roa"]


def label(spec: dict) -> str:
    def one(m, s):
        return f"{'low' if s < 0 else 'high'} {m.replace('_', ' ')}"
    if spec["kind"] == "single":
        text = one(spec["metric"], spec["sign"]).capitalize()
    elif spec["kind"] == "composite":
        text = " + ".join(one(m, s) for m, s in spec["parts"]).capitalize()
    else:
        text = f"Timed blend of {len(spec['pool'])} factors"
    if spec.get("neutralize"):
        text += ", factor-neutral"
    return text


def _metrics_of(spec):
    if spec["kind"] == "single":
        return [(spec["metric"], spec["sign"])]
    return [tuple(p) for p in spec.get("parts", spec.get("pool", []))]


def propose(registry: list[dict], results: dict[str, dict], generation: int, budget: int,
            available: set[str] | None = None) -> list[dict]:
    """Return new hypotheses for this generation. Caller registers them before evaluation."""
    seen = {h["id"] for h in registry}
    new: list[dict] = []

    def add(spec, name, rationale, parent=None, role="Fundamental Analyst", reason=None):
        sid = spec_id(spec)
        if available is not None and not {m for m, _ in _metrics_of(spec)} <= available:
            return False          # Data for this metric is not loaded; do not spend a trial.
        if sid in seen or len(new) >= budget:
            return False          # Archivist: already tested, or budget spent.
        seen.add(sid)
        new.append(dict(id=sid, name=name or label(spec), spec=spec, generation=generation,
                        parent=parent, role=role, rationale=rationale, trigger=reason))
        return True

    if generation == 0:
        for name, spec, why in NAMED:
            add(spec, name, why)
        return new

    if generation>=5 and available is not None:
        from lab.discovery.frontier import IDEAS
        for key,(family,why) in IDEAS.items():
            add(dict(kind="single",metric=key,sign=1),None,why,
                role="Innovation researcher" if family in ("agents","innovation") else "Fundamental Analyst",
                reason=f"generation_{generation}")
    # Quant Researcher: respond to the adversary's stated reasons, best evidence first.
    evaluated = [h for h in registry if h["id"] in results and results[h["id"]].get("t") is not None]
    evaluated.sort(key=lambda h: -results[h["id"]]["t"])
    best_single = [h for h in evaluated if h["spec"]["kind"] == "single" and results[h["id"]]["t"] >= 1.5]
    exploit = max(1, budget * 6 // 10)
    for h in evaluated:
        if len(new) >= exploit:
            break
        r, spec = results[h["id"]], h["spec"]
        failed = set(r["failed"])
        if r["t"] < 1.0 or {"filing_delay", "survivorship", "ticker_mapping", "coverage"} & failed:
            continue  # Weak or structurally suspect: do not spend budget refining it.
        if "factor_controls" in failed and not spec.get("neutralize"):
            add(dict(spec, neutralize=list(CONTROLS)), None,
                "Removes the size, momentum, reversal, volatility and beta exposure the adversary flagged.",
                parent=h["id"], role="Quant Researcher", reason="factor_controls")
        if failed & {"multiple_testing", "signal", "leave_one_year_out"} and spec["kind"] != "timing":
            mine = {m for m, _ in _metrics_of(spec)}
            fam = {METRICS[m].family for m in mine}
            for partner in best_single:
                pm = partner["spec"]["metric"]
                if pm in mine or METRICS[pm].family in fam:
                    continue
                parts = sorted([*map(list, _metrics_of(spec)), [pm, partner["spec"]["sign"]]])
                if len(parts) > 3:
                    break
                if add(dict(kind="composite", parts=parts, **({"neutralize": spec["neutralize"]}
                                                                if spec.get("neutralize") else {})),
                       None, f"Combines with an unrelated {METRICS[pm].family} signal to diversify estimation error.",
                       parent=h["id"], role="Quant Researcher", reason=sorted(failed & {"multiple_testing", "signal",
                                                                                        "leave_one_year_out"})[0]):
                    break
    # Fundamental Analyst: untested metrics in stated priority, with their prior sign only.
    for m in EXPLORE_ORDER:
        add(dict(kind="single", metric=m, sign=METRICS[m].prior), None, METRICS[m].describe,
            role="Fundamental Analyst", reason="unexplored")
    return new
