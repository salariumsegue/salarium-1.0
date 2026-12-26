"""Competing, deterministic economic hypotheses. No target-return inputs.

Roles supply economic constraints, not finished specifications. Generate a
driver and a distinct capacity/confirmation variable, then use information
available before this round to allocate the fixed trial budget.
"""
from collections import Counter
from itertools import product
import hashlib
import json

import numpy as np
import pandas as pd

from lab.discovery.adaptive import support, FIRST_TEST
from lab.discovery.adversary import signal_coverage
from lab.discovery.memory import build_memory
from lab.discovery.signals import METRICS, MIN_NAMES, metric_score, score, spec_id


# Two sets per desk. Never mine alternate signs, training windows or cutoffs.
QUALITY = ("cash_profitability", "roa", "operating_profitability", "accruals", "industry_cash_yield")
FUNDS = ("cash_to_assets", "liquid_buffer", "liquidity", "leverage", "debt_service_buffer")
PRODUCTIVITY = ("turnover_change", "asset_light_growth", "roa_change", "asset_turnover", "earnings_growth")
FLOW = ("volume_pressure", "liquidity_recovery", "lottery_avoidance", "stress_resilience")
INNOVATION = ("research_intensity_strict", "industry_rd_productivity", "industry_rd_value")
PAYOUT = ("reported_payout_yield", "repurchase_intensity")
INSIDERS = ("insider_net", "insider_breadth", "insider_buying")
LANGUAGE = ("filing_similarity", "filing_length_change")
ROLES = (
    ("Insider conviction", INSIDERS, QUALITY, "joint",
     "Insider demand may be more informative when operating results support management's conviction."),
    ("Annual reporting", LANGUAGE, PRODUCTIVITY, "joint",
     "Productivity gains may persist when annual disclosures show less disruption."),
    ("Innovation", INNOVATION, PAYOUT + FUNDS, "joint",
     "Research investment is more credible when the business can finance it internally."),
    ("Capital discipline", PAYOUT, QUALITY, "joint",
     "Distributions backed by recurring operating performance are less likely to reverse."),
    ("Credit", QUALITY, FUNDS, "joint",
     "Operating strength may be hard to sustain without balance-sheet capacity."),
    ("Operations", PRODUCTIVITY, QUALITY, "reinforce",
     "Productive deployment of assets should matter more when operations generate cash or profit."),
    ("Market structure", FLOW, FUNDS + QUALITY, "reinforce",
     "A trading imbalance or liquidity change may reflect temporary pressure when financial capacity is strong."),
    ("Cycle", FUNDS + ("stress_resilience",), PRODUCTIVITY + QUALITY, "rotation",
     "Financing constraints should matter more in stressed markets, productive efficiency in quieter markets."),
    ("Valuation", ("earnings_yield", "book_to_market", "sales_to_price", "industry_cash_yield"),
     PRODUCTIVITY, "joint", "A cheap business may avoid a value trap when capital is used productively."),
)
ML = (
    ("forest", "Cash-flow interactions", (QUALITY, PRODUCTIVITY + ("asset_growth", "liquidity_recovery"),
                                         FUNDS + ("stress_resilience",)),
     "Profitability may be more durable under disciplined expansion or easing liquidity pressure when the firm can withstand shocks."),
    ("boost", "Liquidity interactions", (FLOW[:2], FLOW[2:], FUNDS + QUALITY),
     "Liquidity conditions may change the sensitivity of downside resilience or speculative demand to financing."),
)


def priority(memory, name):
    """Penalize repeated confounding, instability and fees. Never optimize on raw t."""
    past = memory["metrics"].get(name)
    if not past:
        return 0.
    n = past["tested"]
    failures = past["failures"]
    penalty = sum(failures.get(g, 0) for g in (
        "factor_controls", "costs_25bps", "costs_50bps", "placebo", "leave_one_year_out"))
    return (past["factor_pass"] + past["cost_pass"] - .25 * penalty) / (n + 2) - .08 * n


def name_of(key):
    prefix = "low " if METRICS[key].prior < 0 else ""
    return prefix + key.replace("_", " ").replace("industry rd", "industry R&D")


def counterexample(memory, available):
    """Use the biggest previous factor collapse, never the sealed outcomes."""
    candidates = []
    for hid, row in memory["trials"].items():
        if (len(row["metrics"]) != 1 or row["metrics"][0] not in available
                or not (row["coverage"] and row["coverage"] >= .5)
                or (row["t"] or 0) < 1 or "factor_controls" not in row["failed"]
                or (row["factor_t_loss"] or 0) < .5
                or {"survivorship", "filing_delay", "ticker_mapping"}.intersection(row["failed"])):
            continue
        candidates.append((row["factor_t_loss"], hid, row["metrics"][0]))
    return max(candidates, default=None)


def history_ranks(panel, registry):
    """Reconstruct comparable static ranks on today's discovery inputs, without labels."""
    ranks, skipped = {}, []
    for h in registry:
        spec = h["spec"]
        if spec["kind"] in {"ml", "timing"}:
            # Replaying fitted or timed predictions would require outcome history.
            continue
        try:
            signal = score(panel, spec)
        except (KeyError, AttributeError):
            # Inputs for some legacy signals are optional. Never invent their scores.
            skipped.append(h["id"])
            continue
        if signal.notna().any():
            ranks[h["id"]] = signal.groupby(panel.date).rank(pct=True)
        else:
            skipped.append(h["id"])
    return ranks, skipped


def historical_match(signal, past_ranks, dates):
    """Compare co-observed monthly percentile ranks, with adequate breadth and history."""
    ranked = signal.groupby(dates).rank(pct=True)
    matches = []
    for hid, other in past_ranks.items():
        common = ranked.notna() & other.notna()
        if common.sum() < 24 * MIN_NAMES:
            continue
        valid = common & common.groupby(dates).transform("sum").ge(MIN_NAMES)
        months = int(dates[valid].nunique())
        if months < 24:
            continue
        corr = ranked[valid].corr(other[valid])
        if np.isfinite(corr) and abs(corr) >= .92:
            matches.append((abs(corr), hid, round(float(corr), 5), months))
    if matches:
        _, hid, correlation, months = max(matches)
        return dict(previous=hid, correlation=correlation, months=months)
    return None


def generate(registry, results, generation, budget, panel):
    if generation < 7 or budget < 1:
        raise ValueError("Expected generation >= 7 and a positive budget")
    # Closed input list. A change to forward returns cannot change a proposal.
    p = panel.drop(columns=["fwd"], errors="ignore")
    memory = build_memory(registry, results)
    if memory["pending"]:
        raise ValueError("Complete registered trials before generating new proposals")
    snapshot = hashlib.sha256(json.dumps(memory, sort_keys=True, allow_nan=False).encode()).hexdigest()
    rank, support_by_key = {}, {}
    keys = {m for _, left, right, _, _ in ROLES for m in left + right}
    keys.update(m for _, _, groups, _ in ML for group in groups for m in group)
    for m in sorted(keys):
        try:
            s = metric_score(p, m, METRICS[m].prior)
        except (KeyError, AttributeError):
            continue
        support_by_key[m] = signal_coverage(s, p)
        if support_by_key[m] >= .5 and (s.groupby(p.date).nunique() > 1).sum() >= 24:
            rank[m] = s
    past = {h["id"] for h in registry}
    blocked = Counter()
    matches = []
    # The same input set with another learner or feature ordering does not earn
    # another trial. No training labels or fitted model outputs are used.
    prior_learning = {tuple(sorted(m for m, _ in h["spec"]["parts"])): h["id"]
                      for h in registry if h["spec"]["kind"] == "ml"}
    proposals = {}
    historical_pairs = Counter(tuple(sorted(m for m, _ in h["spec"].get("parts", ())))
                               for h in registry)
    def offer(role, keys, operator, why, model=None):
        if not set(keys) <= rank.keys():
            blocked["input_coverage_or_variation"] += 1
            return
        if len({METRICS[m].family for m in keys}) < len(keys):
            blocked["related_inputs"] += 1
            return
        # Symmetric rules and learners have canonical feature order.
        if operator == "joint" or model:
            keys = tuple(sorted(keys))
        parts = [[m, METRICS[m].prior] for m in keys]
        spec = (dict(kind="ml", model=model, parts=parts) if model else
                dict(kind="mechanism", operator=operator, parts=parts))
        hid = spec_id(spec)
        if hid in past or hid in proposals:
            blocked["duplicate"] += 1
            return
        ok = pd.concat([rank[m].notna() for m in keys], axis=1).all(axis=1)
        if model:
            ok &= p.date.dt.year >= FIRST_TEST
        if model or operator == "rotation":
            ok &= p.stress.notna()
        breadth = signal_coverage(ok.where(ok), p)
        if breadth < .5:
            blocked["joint_coverage"] += 1
            return
        pair = tuple(sorted(keys))
        if model and pair in prior_learning:
            blocked["prior_learner_inputs"] += 1
            matches.append(dict(candidate=hid, previous=prior_learning[pair], method="same_model_inputs"))
            return
        strength = sum(priority(memory, m) for m in keys) / len(keys)
        utility = strength + .5 * breadth - .5 * historical_pairs[pair]
        proposals[hid] = (utility, role, keys, spec, why)

    for role, drivers, modifiers, op, why in ROLES:
        for keys in product(drivers, modifiers):
            offer(role, keys, op, why)
    # An extra desk exists only when the actual ledger supplies a failure to diagnose.
    example = counterexample(memory, rank)
    if example and {"size","mom12_1","vol60","beta","rev1m"} <= set(p):
        _, _, driver = example
        for modifier in FUNDS + QUALITY:
            offer("Counterexample", (driver, modifier), "residual",
                  f"Can the unexplained part of {name_of(driver)} identify mispricing when "
                  f"{name_of(modifier)} supports the firm's capacity to absorb a shock?")
    for model, role, groups, why in ML:
        for keys in product(*groups):
            offer(role, keys, None, why, model)
    # First round gives different desks an opportunity. Later slots penalize
    # reused features. No more than one learner per model or two per desk.
    chosen, used, seats, representatives = [], Counter(), Counter(), []
    prior_ranks, unavailable = history_ranks(p, registry) if proposals else ({}, [])
    selected_models = set()
    while proposals and len(chosen) < budget:
        def order(hid):
            value, role, keys, _, _ = proposals[hid]
            return seats[role], -value + .25 * sum(used[m] for m in keys), hid
        hid = min(proposals, key=order)
        utility, role, keys, spec, why = proposals.pop(hid)
        model = spec.get("model")
        if seats[role] >= (1 if model or role == 'Counterexample' else 2) or any(used[k] >= 3 for k in keys):
            blocked["diversity_limit"] += 1
            continue
        # The budget is a ceiling. Require positive marginal evidence for a
        # second idea from the same desk and never reuse a learner's input set.
        if seats[role] and utility - .25 * sum(used[k] for k in keys) <= 0:
            blocked["marginal_quality"] += 1
            continue
        if model and keys in selected_models:
            blocked["duplicate_learner_inputs"] += 1
            continue
        signal = support(p, spec)
        if signal_coverage(signal, p) < .5:
            blocked["joint_coverage"] += 1
            continue
        if not model:
            if (signal.groupby(p.date).nunique() >= 5).sum() < 24 or any(
                abs(signal.corr(v)) >= .92 for v in representatives
            ):
                blocked["redundancy"] += 1
                continue
            match = historical_match(signal, prior_ranks, p.date)
            if match:
                blocked["historical_redundancy"] += 1
                matches.append(dict(candidate=hid, method="rank_correlation", **match))
                continue
            representatives.append(signal)
        else:
            selected_models.add(keys)
        title = {"reinforce": "Confirmation", "joint": "Joint strength", "rotation": "Volatility rotation",
                 "residual": "Unexplained variation", "boost": "Gradient boosting", "forest": "Random forest"}[model or spec.get("operator")]
        names = [name_of(k) for k in keys]
        description = {
            "residual": "Strip the strongest current style exposure and scale the remaining rank by financial strength.",
            "joint": "Use the weaker of the two signed percentile ranks.",
            "reinforce": "Scale the first signed rank by one plus the second centered rank.",
            "rotation": "Weight the first rank 75% in high volatility and 25% in low volatility.",
        }.get(spec.get("operator"), "Fit on settled outcomes and include the known market state.")
        relevant = [h for h in registry if set(memory["trials"][h["id"]]["metrics"]) & set(keys)]
        chosen.append(dict(id=hid, name=title + " · " + " / ".join(names), spec=spec,
                           generation=generation, role=role, rationale=why + " " + description,
                           trigger="factor_controls" if role == "Counterexample" else "evidence_and_breadth",
                           parent=example[1] if role == "Counterexample" else None, memory_sha256=snapshot,
                           related_trials=[h["id"] for h in relevant],
                           support=round(signal_coverage(signal,p), 6), priority=round(utility, 6)))
        seats[role] += 1
        used.update(keys)
    return chosen, dict(generation=generation, memory_sha256=snapshot, completed=memory["completed"],
                        support={k:round(v, 5) for k,v in support_by_key.items()},
                        budget=budget, selected=len(chosen), matches=matches, unavailable=unavailable,
                        rejected=dict(blocked), allocated=dict(seats),
                        # One item per *selected* thesis, including a support-only estimate for ML.
                        candidates=[{k:h[k] for k in ("id","name","role","support")} for h in chosen])
