"""Scheduled retries should repair missing outputs, never rewrite good forecasts."""
from datetime import datetime, timezone
import hashlib
import json

import pytest

from scripts.close_preflight import due
from scripts.export_visitor_tools import write_json
from scripts.paper_calendar import expected


DATE = "2026-12-24"


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def test_chart_alone_does_not_suppress_research_and_bad_hash_fails(tmp_path):
    data = tmp_path / "web/public/data"
    put(data / "continuation.json", {"points": [{"date": DATE}]})
    for report, folder in (("lab", "research_ledger/signals"), ("study", "study_ledger/v2/forecasts")):
        assert due("research", DATE, "schedule", tmp_path)
        path = tmp_path / folder / f"{DATE}.json"
        put(path, {"as_of": DATE})
        put(data / f"{report}.json", {"date": DATE, "hash": hashlib.sha256(path.read_bytes()).hexdigest(),
                                      "validation": {"status": "collecting"}})
    assert not due("research", DATE, "schedule", tmp_path)
    assert due("research", DATE, "pull_request", tmp_path)
    assert due("research", "2026-12-28", "schedule", tmp_path)
    put(tmp_path / "research_ledger/signals" / f"{DATE}.json", {"changed": True})
    with pytest.raises(ValueError, match="checkpoint"):
        due("research", DATE, "schedule", tmp_path)


def test_visitor_holiday_skip_manual_correction_and_partial_repair(tmp_path):
    target = expected(datetime(2026, 12, 26, 13, tzinfo=timezone.utc))
    assert target == DATE
    data = tmp_path / "web/public/data"
    visitor = data / "visitor"
    put(data / "forward_paper_snapshot.json", {"provenance": {"model_sha256": "frozen"}})
    put(visitor / "latest.json", {"date": target, "rows": [{}], "count": 1, "model": {"sha256": "frozen"}})
    put(visitor / "challenge.json", {"dates": [target]})
    put(visitor / "panel.json", {"dates": ["2026-12-16"]})
    put(visitor / "tickers.json", {"tickers": [["A", "A", "A.json"]]})
    for filename in ("walkforward_scores.csv.gz", "walkforward_manifest.json", "frozen_forecasts.csv.gz"):
        put(tmp_path / "reports/visitor" / filename, {})
    assert due("visitor", target, "schedule", tmp_path)
    put(visitor / "tickers/A.json", {})
    assert not due("visitor", target, "schedule", tmp_path)
    assert due("visitor", target, "workflow_dispatch", tmp_path)
    assert due("visitor", "2026-12-28", "schedule", tmp_path)
    put(visitor / "challenge.json", {"dates": ["2026-12-23"]})
    assert due("visitor", target, "schedule", tmp_path)


def test_export_timestamps_change_only_when_data_changes(tmp_path):
    path = tmp_path / "latest.json"
    write_json({"generated_at_utc": "first", "close": 100}, path)
    original = path.read_bytes()
    write_json({"generated_at_utc": "retry", "close": 100}, path)
    assert path.read_bytes() == original
    corrected = {"generated_at_utc": "revision", "close": 100.01}
    write_json(corrected, path)
    assert json.loads(path.read_bytes()) == corrected
