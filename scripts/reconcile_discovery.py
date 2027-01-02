"""Read-only review of completed discovery records and published counts."""
import json
from pathlib import Path
from lab.discovery.adversary import bonferroni_critical
from lab.discovery.run import sha


def review(root=Path(".")):
    ledger = root / "discovery_ledger"
    public = root / "web/public/data"
    summary = json.loads((public / "discovery.json").read_text())
    reg = [json.loads(line) for line in (ledger / "registry.jsonl").read_text().splitlines()]
    names = {r["id"] for r in reg}
    published = {r["id"]: r for r in summary["hypotheses"]}
    files = {p.stem for p in (ledger / "results").glob("*.json")}
    if len(published) != len(summary["hypotheses"]) or len(names) != len(reg) or names != files or names != set(published) or len(names) != summary["trials"]:
        raise ValueError(f"Incomplete or duplicate records. Pending {sorted(names - files)}")
    failures = {}
    for r in reg:
        if r.pop("entry_hash") != sha(r):
            raise ValueError("Changed registration")
        result = json.loads((ledger / "results" / (r["id"] + ".json")).read_text())
        row = published[r["id"]]
        failed = list(result["failed"])
        if (result["t"] is not None and result["t"] < bonferroni_critical(len(names))
                and "multiple_testing" not in failed):
            failed.append("multiple_testing")
        if (failed != row["failed"] or row["generation"] != r["generation"] or row["spec"] != r["spec"]
                or any(result[k] != row[k] for k in ("attacks", "t"))):
            raise ValueError(f"Publication mismatch {r['id']}")
        for k in failed:
            failures[k] = failures.get(k, 0) + 1
    openings = ledger / "holdout_openings.jsonl"
    count = len(openings.read_text().splitlines()) if openings.exists() else 0
    cutoff = round(bonferroni_critical(len(names)), 3)
    if (failures != summary["rejection_reasons"] or count != summary["holdout_openings"]
            or cutoff != summary["critical_t"]):
        raise ValueError("Summary mismatch")
    generation = max(r["generation"] for r in reg)
    rows = [r for r in published.values() if r["generation"] == generation]
    return dict(generation=generation, tested=len(rows), trials=len(names), cutoff=cutoff,
                best_t=max((r["t"] for r in rows if r["t"] is not None), default=None),
                best_controlled_t=max((a["value"] for r in rows for a in r["attacks"]
                                       if a["name"] == "factor_controls" and a["value"] is not None), default=None),
                failures=failures, openings=count, new_accounts=summary["new_accounts"],
                vintage=summary["inputs"]["fetched"])


if __name__ == "__main__":
    print(json.dumps(review()))
