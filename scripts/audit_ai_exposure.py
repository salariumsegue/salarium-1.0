"""Read-only diagnostics. Run python -m scripts.audit_ai_exposure from repo root."""
import json
from itertools import groupby
from pathlib import Path
from statistics import mean

from src.multi_portfolio import target_weights


def target(nav, peak, cap=.75):
    if not 0 < nav <= peak:
        raise ValueError("Bad high-water mark")
    return target_weights({"stock": 1.}, {"controller": True, "oil_budget": 0},
                          nav, peak, baseline=cap)["stock"]


def bounds(rows, end, cap):
    """Month-end samples miss some peaks. Targets inferred here are upper bounds."""
    peak = 100000.
    result = []
    for row in rows:
        date = row["date"]
        if date > end:
            break  # terminal partial month is labelled with the future calendar end
        nav = row["ai_buildout"]
        if result and result[-1]["date"] >= date:
            raise ValueError("Unordered NAV")
        peak = max(peak, nav)
        result.append(dict(date=date, max_target=target(nav, peak, cap),
                           governed=nav, full=row["ai_buildout_full"]))
    return result


def audit(research, paper):
    cap = research["rules"]["baseline_equity_exposure"]
    path = bounds(research["monthly_value_of_100k"], research["period"]["end"], cap)
    runs = [list(g) for low, g in groupby(path, lambda r: r["max_target"] < .40) if low]
    longest = max(runs, key=len, default=[])
    pairs = [(b["governed"]/a["governed"]-1, b["full"]/a["full"]-1)
             for a, b in zip(path, path[1:]) if a["max_target"] < .40]
    observed = paper["portfolio"]["observations"]
    metrics = research["metrics"]
    return {
        "reported_mean_equity": research["portfolio"]["average_equity_exposure"],
        "first_paper_date": observed[0]["date"] if observed else None,
        "first_paper_equity": sum(h["weight"] for h in observed[0]["holdings"]
                                  if h["ticker"] != "BIL") if observed else None,
        "target_by_loss_pct": {d: round(target(100-d, 100, cap), 6) for d in [0, 10, 15, 20, 22]},
        "completed_months": len(path),
        "hypothetical_reset_below_40pct": sum(map(len, runs)),
        "longest_run": [longest[0]["date"], longest[-1]["date"], len(longest)] if longest else [],
        "following_complete_months": len(pairs),
        "mean_next_return_by_full_equity_direction": {
            label: {"n": len(g), "governed": mean(a for a,b in g), "full": mean(b for a,b in g)}
            for label, positive in [("up", True), ("down_or_flat", False)]
            if (g := [(a,b) for a,b in pairs if (b>0) == positive])
        },
        "historical": {k:{m:metrics[k][m] for m in ("annualized_return","max_drawdown","sharpe")}
                       for k in ["ai_buildout","ai_buildout_full"]},
        "policy_change": False,
    }


if __name__ == "__main__":
    data = Path("web/public/data")
    print(json.dumps(audit(json.loads((data/"ai_buildout_research.json").read_text()),
                           json.loads((data/"paper_portfolio_ai.json").read_text())), indent=2))
