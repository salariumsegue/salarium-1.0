"""Read-only forecast chain, settlement calendar and maturity checks."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path

from scripts.paper_calendar import expected, session


def advance(stamp, count):
    day = date.fromisoformat(stamp)
    while count:
        day += timedelta(days=1)
        count -= int(session(day))
    return day.isoformat()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(root, target):
    report = json.loads((root / "web/public/data/study.json").read_bytes())
    folder = root / "study_ledger/v2"
    files = sorted((folder / "forecasts").glob("*.json"))
    outcomes = {p.stem: p for p in (folder / "outcomes").glob("*.json")}
    if not files or files[-1].stem != report["date"] or len(files) != report["forecasts"]:
        raise ValueError("Study checkpoint differs from dated records")
    if report["date"] > target:
        raise ValueError("Future forecast")
    gaps = []
    prior, last, previous_end = None, None, None
    first_due = next_test = None
    settled = selected = 0
    for path in files:
        day = path.stem
        row = json.loads(path.read_bytes())
        if last:
            gap = advance(last, 1)
            while gap < day:
                gaps.append(gap)
                gap = advance(gap, 1)
        if not session(date.fromisoformat(day)) or row["as_of"] != day:
            raise ValueError(f"Invalid forecast session {day}")
        if row["parent"] != prior or row["lock"] != report["lock"] or row["source"] != digest(
                root / "research_ledger/signals" / path.name):
            raise ValueError(f"Forecast chain broken at {day}")
        prior, last = digest(path), day
        entry, end = advance(day, 1), advance(day, 21)
        if row["test"]:
            if previous_end and entry < previous_end:
                raise ValueError(f"Overlapping validation cohort {day}")
            previous_end = end
        if day not in outcomes:
            if end <= report["date"]:
                raise ValueError(f"Unsettled mature forecast {day}, due {end}")
            first_due = first_due or end
            if row["test"]:
                next_test = next_test or end
            continue
        result = json.loads(outcomes[day].read_bytes())
        if (result["as_of"], result["forecast"], result["entry"], result["end"]) != (day, prior, entry, end):
            raise ValueError(f"Settlement mismatch {day}")
        if not end <= result["recorded"] <= report["date"]:
            raise ValueError(f"Early or future outcome {day}")
        settled += 1
        selected += int(row["test"])
    stamp = sha256("".join(digest(outcomes[d]) for d in sorted(outcomes)).encode()).hexdigest()
    if (len(outcomes) != settled or settled != report["settled"] or stamp != report["outcome_hash"]
            or report["hash"] != prior or selected != report["validation"]["n"]):
        raise ValueError("Forward checkpoint does not reconcile")
    return dict(missing_sessions=gaps, as_of=last, target=target, forecasts=len(files), settled=settled,
                independent=selected, required=report["validation"]["required"],
                earliest_pending=first_due, next_validation_end=next_test)


if __name__ == "__main__":
    record = check(Path("."), expected(datetime.now(timezone.utc)))
    print("FORWARD_CHECK", json.dumps(record))
    if record["missing_sessions"]:
        print("::warning::No forward observations for " + ", ".join(record["missing_sessions"]))
    if record["as_of"] != record["target"]:
        raise SystemExit(f"Forecast publication behind {record['target']}")
