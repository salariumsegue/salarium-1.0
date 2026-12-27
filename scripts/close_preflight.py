"""Check dated outputs before automatic refreshes. Manual corrections always run."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import sys

from scripts.paper_calendar import expected


def read(path):
    return json.loads(path.read_bytes())


def research_current(root, target):
    public = root / "web/public/data"
    if read(public / "continuation.json")["points"][-1]["date"] != target:
        return False
    # A chart can publish before either immutable forecast is ready.
    for name, folder in (("lab", "research_ledger/signals"), ("study", "study_ledger/v2/forecasts")):
        report = read(public / f"{name}.json")
        if report["date"] != target:
            return False
        record = root / folder / f"{target}.json"
        if not record.is_file():
            return False
        if hashlib.sha256(record.read_bytes()).hexdigest() != report["hash"]:
            raise ValueError(f"{name} forecast differs from the public checkpoint")
    return report["validation"]["status"] != "complete" or "sensitivity" in report


def visitor_current(root, target):
    public = root / "web/public/data"
    visitor = public / "visitor"
    latest = read(visitor / "latest.json")
    if latest["date"] != target or read(visitor / "challenge.json")["dates"][-1] != target:
        return False
    if not latest["count"] or len(latest["rows"]) != latest["count"]:
        return False
    if any((row.get("c") or 0) <= 0 for row in latest["rows"]):
        return False
    model = read(public / "forward_paper_snapshot.json")["provenance"]["model_sha256"]
    if latest["model"]["sha256"] != model:
        return False
    if not read(visitor / "panel.json")["dates"]:
        return False
    index = read(visitor / "tickers.json")["tickers"]
    if not index or not all(Path(f).name == f and (visitor / "tickers" / f).is_file()
                            for _, _, f in index):
        return False
    return all((root / "reports/visitor" / f).is_file() for f in (
        "walkforward_scores.csv.gz", "walkforward_manifest.json", "frozen_forecasts.csv.gz"))


def due(kind, target, event, root=Path(".")):
    check = {"visitor": visitor_current, "research": research_current}[kind]
    if event != "schedule" and not (kind == "visitor" and event == "push"):
        return True
    try:
        return not check(root, target)
    except (FileNotFoundError, json.JSONDecodeError, KeyError, IndexError, TypeError):
        # Incomplete output must take the normal refresh and validation path.
        return True


if __name__ == "__main__":
    target = expected(datetime.now(timezone.utc))
    kind = sys.argv[1]
    run = due(kind, target, os.environ.get("GITHUB_EVENT_NAME"))
    print(f"{kind} close {target}: {'refresh' if run else 'already published'}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"due={str(run).lower()}", file=output)
