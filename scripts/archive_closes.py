"""Freeze confirmed fallback pairs from the paper job, outside its NAV records."""
import json
from datetime import date
from pathlib import Path
from math import isfinite
import sys


def archive(source, folder, target):
    if date.fromisoformat(target).isoformat() != target:
        raise ValueError("Malformed target")
    if not source.is_file():
        return
    quotes = {}
    for line in source.read_text().splitlines():
        row = json.loads(line)
        if row["date"] != target:
            raise ValueError("Unexpected recovery date")
        for symbol, amount in row["closes"].items():
            if not symbol or not isfinite(amount) or amount <= 0:
                raise ValueError("Invalid fallback record")
            if symbol in quotes and quotes[symbol] != amount:
                raise ValueError(f"Inconsistent recovered price for {symbol}")
            quotes[symbol] = amount
    if quotes:
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / (target + ".json")
        with output.open("x") as out:
            json.dump(dict(date=target, closes=quotes,
                           scope="Confirmed Yahoo fallback pairs in paper job requests, including screen candidates"),
                      out, sort_keys=True, indent=2, allow_nan=False)
            out.write("\n")
        print("Archived", len(quotes), "fallback prices")


if __name__ == "__main__":
    archive(Path(sys.argv[1]), Path("close_audit/observations"), sys.argv[2])
