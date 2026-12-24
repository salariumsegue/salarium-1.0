"""Exchange-session completeness audit. No portfolio dates or values are created."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import json
import os
import sys


# NYSE published full closures, https://www.nyse.com/trade/hours-calendars
# Early closes count as sessions. Extend before 2029, update for exceptional closures.
CLOSED = {
    2026: set("0101 0119 0216 0403 0525 0619 0703 0907 1126 1225".split()),
    2027: set("0101 0118 0215 0326 0531 0618 0705 0906 1125 1224".split()),
    2028: set("0117 0221 0414 0529 0619 0704 0904 1123 1225".split()),
}


def session(day):
    if day.year not in CLOSED:
        raise ValueError(f"Review exchange calendar for {day.year}")
    return day.weekday() < 5 and day.strftime("%m%d") not in CLOSED[day.year]


def expected(now):
    local = now.astimezone(ZoneInfo("America/New_York"))
    # Conservative even for early closes. Both scheduled runs follow 16:00 ET.
    day = local.date() - timedelta(days=int(local.hour < 16))
    while not session(day):
        day -= timedelta(days=1)
    return day.isoformat()


def inspect(book, target):
    dates = [r["date"] for r in book["benchmark"]]
    if not dates or dates != sorted(set(dates)) or dates[-1] != book["signal_date"]:
        raise ValueError("Invalid paper calendar")
    if dates[0] != book["launch_date"] or dates[-1] > target:
        raise ValueError("Launch mismatch or future paper mark")
    if len(book["portfolios"]) != 4 or any(
        [r["date"] for r in p["observations"]] != dates for p in book["portfolios"]
    ):
        raise ValueError("Unsynchronized paper marks")
    day = date.fromisoformat(dates[0])
    through = date.fromisoformat(dates[-1])
    planned = set()
    while day <= through:
        if session(day):
            planned.add(day.isoformat())
        day += timedelta(days=1)
    if set(dates) - planned:
        raise ValueError("Observed a mark outside the session calendar")
    return sorted(planned - set(dates))


def next_session(last):
    day = date.fromisoformat(last) + timedelta(days=1)
    while not session(day):
        day += timedelta(days=1)
    return day.isoformat()


def require_contiguous_advance(last, target):
    """Do not strand a new missing observation by releasing a later date."""
    if last < target and next_session(last) != target:
        raise ValueError(
            f"Unpublished session {next_session(last)} precedes {target}; "
            "review date-ordered recovery before advancing"
        )


def main():
    preflight = len(sys.argv) == 1
    target = expected(datetime.now(ZoneInfo("UTC"))) if preflight else date.fromisoformat(sys.argv[1]).isoformat()
    book = json.loads(Path("web/public/data/paper_portfolios.json").read_text())
    gaps = inspect(book, target)
    print("Expected", target, "last published", book["signal_date"], "prior missing sessions", len(gaps))
    if gaps:
        print("::warning::Paper observations incomplete. Historical returns span gaps. Missing:", ",".join(gaps))
    if preflight:
        require_contiguous_advance(book["signal_date"], target)
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as out:
                print("target=" + target, file=out)
                print("due=" + str(book["signal_date"] < target).lower(), file=out)
    elif book["signal_date"] != target:
        raise ValueError(f"Stale paper valuation. Expected {target}, saw {book['signal_date']}")


if __name__ == "__main__":
    main()
