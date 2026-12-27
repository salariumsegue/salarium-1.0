"""Read discovery results only. Never build a panel, score a trial or open the holdout."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median


def audit(root: Path, through: int = 6) -> dict:
    rows = [json.loads(line) for line in (root / "registry.jsonl").read_text().splitlines() if line.strip()]
    selected = [h for h in rows if h["generation"] <= through]
    ids = [h["id"] for h in selected]
    if not selected or len(ids) != len(set(ids)):
        raise ValueError("Expected unique, nonempty discovery registry")
    p_values, passed, directional, missing = [], [], [], []
    sole_blocker = multiple_failed = signal_failed = 0
    for h in selected:
        path = root / "results" / (h["id"] + ".json")
        record = json.loads(path.read_text())
        tests = {a["name"]: a for a in record["attacks"]}
        failed = {name for name, a in tests.items() if not a["passed"]}
        multiple_failed += "multiple_testing" in failed
        signal_failed += "signal" in failed
        placebo = tests.get("placebo")
        p = placebo["value"] if placebo else None
        if p is None:
            missing.append(h["id"])
            continue
        if not 0 <= p <= 1:
            raise ValueError(f"Invalid placebo value in {path}")
        p_values.append(p)
        sole_blocker += failed == {"placebo"}
        item = dict(id=h["id"], name=h["name"], t=record["t"], p=p, failed=sorted(failed))
        if placebo["passed"]:
            passed.append(item)
        if tests["signal"]["passed"]:
            directional.append(item)
    return dict(through=through, registered=len(ids), missing_p=missing,
                placebo_failed=len(p_values) - len(passed), placebo_only_failure=sole_blocker,
                median_p=median(p_values) if p_values else None,
                signal_failed=signal_failed, multiple_testing_failed=multiple_failed,
                placebo_passes=passed, directional_passes=directional)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, default=6, help="Last generation to include")
    args = parser.parse_args()
    print(json.dumps(audit(Path("discovery_ledger"), args.through), indent=2, allow_nan=False))
