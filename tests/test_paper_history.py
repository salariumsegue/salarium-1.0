from copy import deepcopy
import json
from pathlib import Path

import pytest

from scripts.check_paper_history import check, PUBLIC


def test_history_reconciliation():
    current = json.loads(Path(PUBLIC).read_text())
    old = deepcopy(current)
    old["benchmark"].pop()
    for account in old["portfolios"]:
        account["observations"].pop()
    date = current["signal_date"]
    check(old, current, date)
    check(current, current, date)
    for field in ("price", "calendar", "rewrite", "benchmark"):
        bad = deepcopy(current)
        rows = bad["portfolios"][0]["observations"]
        if field == "price":
            rows[-1]["holdings"][0]["price"] *= 1.2
        elif field == "calendar":
            rows.pop()
        elif field == "rewrite":
            rows[0]["recorded_at"] = "revised"
        else:
            bad["benchmark"][0]["nav"] += 1
        with pytest.raises(ValueError):
            check(old, bad, date)
