"""Verify the experimental AI book without affecting the four governed accounts."""
import json
import math
from pathlib import Path
import subprocess
import sys

from scripts.paper_calendar import session
from datetime import date

PUBLIC = "web/public/data/paper_portfolio_ai.json"


def check(old, book, target):
    marks = book["benchmark"]
    legs = book["portfolio"]["observations"]
    dates = [m["date"] for m in marks]
    if (not book.get("paper_only") or book["signal_date"] != target or not dates
            or dates[-1] != target or dates != sorted(set(dates))
            or any(not session(date.fromisoformat(d)) for d in dates)):
        raise ValueError("Missing or invalid AI paper close")
    if (book["config_sha256"] != old["config_sha256"]
            or len(marks) > len(old["benchmark"]) + 1
            or marks[:len(old["benchmark"])] != old["benchmark"]
            or legs[:len(old["portfolio"]["observations"])] != old["portfolio"]["observations"]
            or [r["date"] for r in legs] != dates):
        raise ValueError("AI book policy or historical observations changed")
    for mark, row in zip(marks, legs):
        if not math.isfinite(mark["nav"]) or mark["nav"] <= 0:
            raise ValueError("Invalid AI benchmark")
        nav = row["nav"]
        if not math.isfinite(nav) or nav <= 0 or not math.isclose(
            sum(h["shares"] * h["price"] for h in row["holdings"]), nav, abs_tol=.01
        ):
            raise ValueError("Unreconciled AI NAV")


if __name__ == "__main__":
    current = json.loads(Path(PUBLIC).read_text())
    if current != json.loads(Path("reports/shadow/paper_ai_state.json").read_text()):
        raise ValueError("AI publication differs from ledger")
    old = json.loads(subprocess.check_output(["git", "show", "HEAD:" + PUBLIC]))
    check(old, current, sys.argv[1])
    print("Reconciled experimental AI paper close", sys.argv[1])
