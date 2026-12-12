"""Fail the scheduled release if any governed account drifts or rewrites history."""
import json
import math
from pathlib import Path
import subprocess


PUBLIC = "web/public/data/paper_portfolios.json"


def check(old, current, signal_date):
    if not current.get("paper_only") or current["signal_date"] != signal_date:
        raise ValueError("Paper close and signal date disagree")
    if old["config_sha256"] != current["config_sha256"]:
        raise ValueError("Unexpected paper policy change")
    benchmark = current["benchmark"]
    dates = [o["date"] for o in benchmark]
    if not dates or dates != sorted(set(dates)) or dates[-1] != signal_date:
        raise ValueError("Invalid benchmark calendar")
    if any(not math.isfinite(r["nav"]) or r["nav"] <= 0 for r in benchmark):
        raise ValueError("Invalid SPY value")
    prior = old["benchmark"]
    if benchmark[:len(prior)] != prior or len(benchmark) > len(prior) + 1:
        raise ValueError("Benchmark history changed or backfilled")
    before = {p["key"]: p["observations"] for p in old["portfolios"]}
    accounts = current["portfolios"]
    if len(accounts) != 4 or {p["key"] for p in accounts} != {"core", "defensive", "oil", "drawdown"}:
        raise ValueError("Expected four distinct governed portfolios")
    for account in accounts:
        rows = account["observations"]
        previous = before[account["key"]]
        if rows[:len(previous)] != previous or [r["date"] for r in rows] != dates:
            raise ValueError("Account history changed or close missing")
        for row in rows:
            value = sum(h["shares"] * h["price"] for h in row["holdings"])
            nav = row["nav"]
            if not math.isfinite(nav) or nav <= 0 or not math.isclose(value, nav, abs_tol=.01):
                raise ValueError("Unreconciled NAV")
            if not math.isclose(row["return"], nav/current["starting_capital"]-1, abs_tol=1e-9):
                raise ValueError("Inconsistent return")


if __name__ == "__main__":
    current = json.loads(Path(PUBLIC).read_text())
    if current != json.loads(Path("reports/shadow/paper_portfolios_state.json").read_text()):
        raise ValueError("Published accounts differ from the ledger")
    old = json.loads(subprocess.check_output(["git", "show", "HEAD:" + PUBLIC]))
    source = json.loads(Path("web/public/data/forward_paper_snapshot.json").read_text())
    check(old, current, source["latest_signal_state"]["date"])
    print("Reconciled", current["signal_date"], "against prior ledger and SPY")
