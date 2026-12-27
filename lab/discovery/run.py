"""Run research generations and publish the record.

python -m lab.discovery.run --inputs data/phase2/inputs --generations 1

Order per generation: propose, register (written to disk before any scoring),
attack in the discovery window, open the sealed holdout only for survivors,
publish. Registry entries are append-only and hash-checked on every run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from lab.discovery import adversary, generator, disclosures
from lab.discovery.adaptive import support, with_state
from lab.discovery.agents import generate
from lab.discovery.memory import build_memory
from lab.discovery.panel import build_panel, load_discovery_inputs, members_on
from lab.discovery.signals import METRICS, available_metrics, canonical, ic_series, metric_score, score, with_controls

PROTOCOL = Path("lab/discovery/protocol.json")
LEDGER = Path("discovery_ledger")
PUBLIC = Path("web/public/data/discovery.json")
UNIVERSE = Path("web/public/data/universe_pit.json")
ESTIMATES = Path("web/public/data/estimates_log.json")
MEMBERSHIP = Path("data/phase2/sp500_membership.csv")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(data) -> str:
    return hashlib.sha256((data if isinstance(data, bytes) else canonical(data).encode())).hexdigest()


class Ledger:
    def __init__(self, root: Path):
        self.root = root
        self.registry_path = root / "registry.jsonl"
        self.holdout_path = root / "holdout_openings.jsonl"
        (root / "results").mkdir(parents=True, exist_ok=True)
        self.registry = [json.loads(line) for line in self._lines(self.registry_path)]
        for h in self.registry:
            body = {k: v for k, v in h.items() if k != "entry_hash"}
            if sha(body) != h["entry_hash"]:
                raise ValueError(f"Registry entry {h['id']} was edited after registration")
        self.results = {p.stem: json.loads(p.read_text()) for p in (root / "results").glob("*.json")}
        self.openings = [json.loads(line) for line in self._lines(self.holdout_path)]

    @staticmethod
    def _lines(path):
        return [l for l in path.read_text().splitlines() if l.strip()] if path.exists() else []

    def register(self, items):
        with self.registry_path.open("a") as f:
            for h in items:
                h = dict(h, registered=now())
                h["entry_hash"] = sha(h)
                f.write(json.dumps(h, sort_keys=True) + "\n")
                self.registry.append(h)

    def save_result(self, hid, result):
        path = self.root / "results" / f"{hid}.json"
        if path.exists():
            raise ValueError(f"Result for {hid} already recorded")
        path.write_text(json.dumps(result, indent=1, sort_keys=True, default=float) + "\n")
        self.results[hid] = result

    def log_opening(self, hid, outcome):
        entry = dict(id=hid, opened=now(), **outcome)
        with self.holdout_path.open("a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        self.openings.append(entry)


def pool_history(panel: pd.DataFrame, registry: list[dict]) -> dict[str, pd.Series]:
    keys = {(m, s) for h in registry if h["spec"]["kind"] == "timing" for m, s in h["spec"]["pool"]}
    keys |= {(m, s) for _, spec, _ in generator.NAMED if spec["kind"] == "timing" for m, s in spec["pool"]}
    return {f"{m}:{s}": ic_series(metric_score(panel, m, s), panel) for m, s in sorted(keys)}


def universe_audit(inp, pit: pd.DataFrame, survivor: pd.DataFrame) -> dict:
    months = []
    first_filing = inp.facts.groupby("ticker").filed.min()
    for d, g in pit.groupby("date"):
        members = members_on(inp.membership, d)
        priced = set(g.ticker)
        months.append(dict(date=str(d.date()), members=len(members), priced=len(priced),
                           with_filings=len(priced & set(first_filing[first_filing < d].index)),
                           with_outcome=int(g.fwd.notna().sum())))
    ew = {}
    for name, panel in (("pit", pit), ("survivor", survivor)):
        ew[name] = panel.groupby("date").fwd.mean().dropna()
    both = ew["pit"].index.intersection(ew["survivor"].index)
    gap = (ew["survivor"][both] - ew["pit"][both])
    unpriced = sorted(set(inp.membership.ticker[(inp.membership.end == "") | (inp.membership.end >= "2010-01-01")])
                      - set(inp.prices.columns))
    first = pd.to_datetime(inp.membership.start).max()
    return dict(
        generated=now(), source="fja05680/sp500 (MIT) dated S&P 500 compositions",
        last_snapshot=str(first.date()), months=months,
        tickers_since_2010=int(len(set(inp.membership.ticker[(inp.membership.end == "") |
                                                             (inp.membership.end >= "2010-01-01")]))),
        unpriced_tickers=len(unpriced), unpriced_examples=unpriced[:40],
        removed_mapped_by_current_ticker=int(inp.cik[(inp.cik.removed) & (inp.cik.cik != "")].shape[0]),
        survivorship=dict(
            months=int(len(both)),
            pit_monthly=round(float(ew["pit"][both].mean()), 5),
            survivor_monthly=round(float(ew["survivor"][both].mean()), 5),
            gap_annualized=round(float((1 + gap.mean()) ** 12 - 1), 4),
            note="Equal-weight 21-session returns of today's members backfilled into the past, minus the members "
                 "actually in the index at each date. Unpriced former members are missing from both, so the "
                 "true gap is larger."))


def summarize(ledger: Ledger, protocol: dict) -> dict:
    trials = len(ledger.registry)
    crit = adversary.bonferroni_critical(trials)
    opened = {o["id"]: o for o in ledger.openings}
    items = []
    for h in ledger.registry:
        r = ledger.results.get(h["id"])
        if not r:
            continue
        failed = list(r["failed"])
        if r.get("t") is not None and r["t"] < crit and "multiple_testing" not in failed:
            failed.append("multiple_testing")   # The bar rises as trials accumulate.
        o = opened.get(h["id"])
        if failed:
            status = "rejected"
        elif o and not o["passed"]:
            status = "failed holdout"
        elif o:
            status = "shadow candidate"
        else:
            status = "awaiting holdout"
        items.append(dict(id=h["id"], name=h["name"], generation=h["generation"], parent=h["parent"],
                          role=h["role"], rationale=h["rationale"], trigger=h.get("trigger"),
                          family=sorted({METRICS[m].family for m, _ in generator._metrics_of(h["spec"])}),
                          spec=h["spec"], ic=r["ic_mean"], t=r["t"], months=r["months"],
                          coverage=r["coverage"], ic_by_year=r["ic_by_year"], attacks=r["attacks"],
                          failed=failed, status=status, holdout=o, by_state=r.get("by_state", {}),
                          controlled_by_state=r.get("controlled_by_state", {})))
    gens = []
    for g in sorted({i["generation"] for i in items}):
        gi = [i for i in items if i["generation"] == g]
        ts = [i["t"] for i in gi if i["t"] is not None]
        best_to_date = max((i["t"] for i in items if i["generation"] <= g and i["t"] is not None), default=None)
        gens.append(dict(generation=g, tested=len(gi), best_t=max(ts) if ts else None,
                         best_t_to_date=best_to_date,
                         survived=sum(not i["failed"] for i in gi),
                         critical_t=round(adversary.bonferroni_critical(
                             sum(1 for i in items if i["generation"] <= g)), 3)))
    reasons = {}
    for i in items:
        for f in i["failed"]:
            reasons[f] = reasons.get(f, 0) + 1
    return dict(generated=now(), protocol=protocol, protocol_hash=sha(protocol), trials=trials,
                critical_t=round(crit, 3), holdout_openings=len(ledger.openings), generations=gens,
                rejection_reasons=dict(sorted(reasons.items(), key=lambda kv: -kv[1])),
                promoted=0, hypotheses=items)


def data_ready(ideas, window, history):
    """Pre-screen support only: no candidate returns, IC, or ledger writes."""
    from lab.discovery.adversary import signal_coverage

    # Timed weights use only historical observations settled before each signal.
    window = window.drop(columns=["fwd"], errors="ignore")
    ready, deferred = [], {}
    for idea in ideas:
        spec = idea["spec"]
        is_learner = isinstance(spec, dict) and spec.get("kind") == "ml"
        s = support(window, spec) if is_learner else score(window, spec, history)
        coverage = signal_coverage(s, window)
        if coverage >= 0.5:
            ready.append(idea)
        else:
            deferred[idea["id"]] = round(coverage, 6)
    return ready, deferred


def check_request(request, ledger, generation, ids):
    if (request["generation"] != generation or request["prior_trials"] != len(ledger.registry)
            or ledger.openings or any(h["id"] not in ledger.results for h in ledger.registry)):
        raise ValueError("Discovery request does not match the completed registry")
    if not ids or sorted(ids) != sorted(request["ids"]) or len(ids) != len(set(ids)):
        raise ValueError("Supported proposals differ from the requested rehearsal")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", type=Path, default=Path("data/phase2/inputs"))
    ap.add_argument("--alt", type=Path, default=Path("data/phase2/alt"))
    ap.add_argument("--generations", type=int, default=1)
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--discovery-request", type=Path, help="One pinned round, no holdout or account actions")
    a = ap.parse_args(argv)
    request = json.loads(a.discovery_request.read_text()) if a.discovery_request else None
    if request is not None and a.generations != 1:
        ap.error("A request must run exactly one generation")
    protocol = json.loads(PROTOCOL.read_text())
    inp = load_discovery_inputs(a.inputs, MEMBERSHIP, a.alt)
    recovered = disclosures.augment(inp)
    start = protocol["panel_start"]
    panels = {"pit": with_controls(build_panel(inp, start)),
              "lag": with_controls(build_panel(inp, start, lag_days=protocol["lag_days"])),
              "survivor": with_controls(build_panel(inp, start, universe="survivor"))}
    from lab.discovery.frontier import enrichment
    for key in panels:
        lag = protocol["lag_days"] if key == "lag" else 0
        enriched = disclosures.enrich_disclosures(enrichment(panels[key], inp, lag), inp, lag)
        panels[key] = with_state(enriched, inp.prices["SPY"])
    reused = sorted(inp.cik.ticker[(inp.cik.removed) & (inp.cik.cik != "")])
    protocol_run = dict(protocol, reused_tickers=reused)
    ledger = Ledger(a.ledger)
    history = pool_history(panels["pit"], ledger.registry)
    start_gen = 1 + max((h["generation"] for h in ledger.registry), default=-1)
    selection = panels["pit"].loc[(panels["pit"].date >= pd.Timestamp(protocol["discovery"][0])) & (panels["pit"].exit_date <= pd.Timestamp(protocol["discovery"][1]))]
    pending = [h for h in ledger.registry if h["id"] not in ledger.results]
    if request is not None and pending:
        raise ValueError("Finish pending registrations before a requested round")
    if pending:   # registered by an interrupted run: evaluate before proposing anything new
        evaluate(pending, ledger, panels, protocol, protocol_run, history, a.inputs)
    rounds = []
    for g in range(start_gen, start_gen + a.generations):
        if g >= 7:
            new, diagnostics = generate(ledger.registry, ledger.results, g,
                                        protocol["budget_per_generation"], selection)
            rounds.append(diagnostics)
        else:
            new = generator.propose(ledger.registry, ledger.results, g, protocol["budget_per_generation"],
                                    available_metrics(selection))
        if request is not None and not new:
            raise ValueError("No proposals for the requested round")
        if not new:
            print(f"generation {g}: nothing new to test")
            break
        new, deferred = data_ready(new, selection, history)
        print(f"generation {g}: support-only deferrals (not registered): {deferred}")
        if request is not None:
            check_request(request, ledger, g, [h["id"] for h in new])
        if not new:
            break
        ledger.register(new)
        evaluate(new, ledger, panels, protocol, protocol_run, history, a.inputs, sealed=request is not None)
    learning = dict(memory=build_memory(ledger.registry, ledger.results), rounds=rounds,
                    disclosures=recovered, support=disclosures.support(selection))
    summary = summarize(ledger, protocol)
    summary["inputs"] = inputs_status(a.inputs, inp)
    if request is not None:
        summary["new_accounts"] = []
    else:
        # Approved rule: a full pass (every attack plus the holdout) becomes a new paper account.
        from lab.discovery import accounts
        added = accounts.promote(summary["hypotheses"])
        accounts.list_on_site(added)
        for cfg in added:
            print(f"::notice::New experimental paper account for {cfg['name']} ({cfg['hypothesis']})")
        registry = json.loads((accounts.ROOT / "registry.json").read_text()) if (accounts.ROOT / "registry.json").exists() else {}
        if registry:
            pit = panels["pit"]
            latest = pit.date.max()
            scores = {}
            for hid, cfg in registry.items():
                s = score(pit, cfg["spec"], history if cfg["spec"]["kind"] == "timing" else None)
                rows = pit.date == latest
                scores[hid] = pd.Series(s[rows].to_numpy(), index=pit.ticker[rows].to_numpy())
            print("queued rebalances:", accounts.plan(accounts.ROOT, scores, latest))
        accounts.publish()
        summary["new_accounts"] = [c["hypothesis"] for c in added]
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.with_name("discovery_learning.json").write_text(
        json.dumps(learning, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
    PUBLIC.write_text(json.dumps(summary, indent=1, default=float) + "\n")
    if request is not None:
        print(f"Discovery only: {summary['trials']} trials, {summary['holdout_openings']} openings")
        return
    UNIVERSE.write_text(json.dumps(universe_audit(inp, panels["pit"], panels["survivor"]), indent=1) + "\n")
    est = estimates_log(a.alt)
    ESTIMATES.write_text(json.dumps(est, indent=1) + "\n")
    update_families(available_metrics(panels["pit"]), est)
    print(f"trials={summary['trials']} critical_t={summary['critical_t']} openings={summary['holdout_openings']}")


FAMILIES = Path("web/public/data/lab_data_families.json")


def update_families(available: set[str], est: dict, path: Path = FAMILIES) -> None:
    """Move a data family's public status forward once its data is actually loaded."""
    if not path.exists():
        return
    doc = json.loads(path.read_text())
    status = {"insider": "in_use" if "insider_buying" in available else None,
              "filing_language": "in_use" if "filing_similarity" in available else None,
              "estimate_revisions": "collecting" if est.get("snapshots") else None}
    changed = False
    for fam in doc["families"]:
        new = status.get(fam["key"])
        if new and fam["status"] != new:
            fam["status"] = new
            if new == "in_use":
                fam["used_by"] = "Discovery engine"
            changed = True
    if changed:
        doc["updated"] = now()[:10]
        path.write_text(json.dumps(doc, indent=2) + "\n")


def estimates_log(alt: Path) -> dict:
    """Forward-only record of consensus EPS trends and revisions. No free history
    exists, so nothing is tested on it until a year of weekly snapshots has settled."""
    snaps = sorted((alt / "estimates").glob("*.csv")) if alt.exists() else []
    weeks = []
    for path in snaps:
        try:
            f = pd.read_csv(path)
        except (pd.errors.EmptyDataError, OSError):
            continue
        if f.empty:
            continue
        row = dict(date=path.stem, tickers=int(f.ticker.nunique()))
        rev = f[(f.get("kind") == "revisions") & (f.get("horizon") == "0q")] if "kind" in f else f.iloc[:0]
        if len(rev) and {"upLast30days", "downLast30days"} <= set(rev.columns):
            up, down = rev.upLast30days.fillna(0).sum(), rev.downLast30days.fillna(0).sum()
            row["upgrade_share_30d"] = round(float(up / (up + down)), 4) if up + down else None
        weeks.append(row)
    first = weeks[0]["date"] if weeks else None
    testable = str((pd.Timestamp(first) + pd.DateOffset(years=1)).date()) if first else None
    return dict(source="Yahoo Finance consensus EPS trend and revisions, logged weekly",
                snapshots=len(weeks), first=first, earliest_test=testable, weeks=weeks[-60:])


def inputs_status(folder: Path, inp) -> dict:
    m = json.loads((folder / "manifest.json").read_text()) if (folder / "manifest.json").exists() else {}
    dl = m.get("sec_download", {})
    cash_flow = set(inp.facts.loc[inp.facts.field == "cfo", "ticker"])
    issuers = pd.to_numeric(inp.cik.loc[inp.cik.ticker.isin(cash_flow), "cik"], errors="coerce")
    return dict(fetched=m.get("generated"), sec_status=m.get("sec_status"), sec_http=dl.get("http"),
                sec_bytes=dl.get("bytes"), sec_archive_modified=dl.get("last_modified"),
                companies=m.get("sec_extract", {}).get("companies_found"),
                fact_rows=m.get("sec_extract", {}).get("fact_rows"),
                tickers=m.get("tickers"), cik_mapped=m.get("cik_mapped"),
                priced=m.get("prices", {}).get("tickers"), prices_last=m.get("prices", {}).get("last"),
                latest_filing=str(inp.facts.filed.max().date()) if len(inp.facts) else None,
                cash_flow_companies=int(issuers[issuers > 0].nunique()),
                cash_flow_tickers=len(cash_flow))


def evaluate(items, ledger, panels, protocol, protocol_run, history, inputs, *, sealed=False):
    for h in items:
        spec = h["spec"]
        res = adversary.attack(spec, panels, protocol_run, len(ledger.registry),
                               ic_history=history if spec["kind"] == "timing" else None)
        revision = "adaptive-v1" if h["generation"] >= 7 else "settled-exits-reviewed-aliases-v2"
        ledger.save_result(h["id"], dict(res, screen_revision=revision, evaluated=now(), inputs=_inputs_digest(inputs)))
        if not sealed and res["survived"] and h["id"] not in {o["id"] for o in ledger.openings}:
            ledger.log_opening(h["id"], adversary.holdout(spec, panels, protocol, history))
        print(f"g{h['generation']} {h['id']} {h['name'][:48]:48s} t={res['t']} failed={','.join(res['failed']) or '-'}")


def _inputs_digest(folder: Path) -> str:
    m = folder / "manifest.json"
    return sha(m.read_bytes())[:16] if m.exists() else "unknown"


if __name__ == "__main__":
    main()
