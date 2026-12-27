"""Small local fixtures, including migration from the nightly archive and cumulative logs."""
import csv
import gzip
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

from scripts import fetch_phase2_data as main
from scripts import fetch_phase2_altdata as alt


def payload(cik):
    return {"cik": cik, "entityName": f"issuer {cik}", "facts": {"us-gaap": {"Assets": {
        "units": {"USD": [{"form": "10-Q/A", "filed": "2026-12-25", "end": "2026-09-30",
                           "val": 0, "accn": "x"}]}}}}}


def test_issuer_update_reconciles_and_replaces_whole_histories(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({
        "sec_status": "updated", "generated": "2026-12-20T10:00:00+00:00", "sec_extract": {"fact_rows": 3},
    }))
    (tmp_path / "cik_map.csv").write_text("cik,entity\n13,old\n8,old\n12,old\n")
    with gzip.open(tmp_path / "sec_facts.csv.gz", "wt", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(main.FIELDS)
        for issuer in [8, 12, 13]:
            writer.writerow([issuer, "us-gaap", "Assets", "USD", "", "2025-12-31", 9,
                             "2026-01-01", "10-K", "FY", 2025, "y"])
    requested = []

    def fetch(kind, cik):
        if kind == "submissions":
            return {"filings": {"recent": {
                "form": ["10-K", "10-Q/A"],
                "filingDate": ["2025-01-01", "2026-12-25" if cik == 8 else "2026-09-01"]}}}
        requested.append(cik)
        return payload(cik)

    client = SimpleNamespace(fetch=fetch, size=10, calls=5)
    dest = tmp_path / "new.gz"
    tx, stats = main.update_facts(client, tmp_path, dest, {8, 12, 13, 25},
                                  datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert requested == [8, 13, 25]  # amended, periodic reconciliation and new issuer
    assert stats["fact_rows"] == 4 and tx["next_bucket"] == 1
    assert pd.read_csv(dest).set_index("cik").val.to_dict() == {8: 0, 12: 9, 13: 0, 25: 0}
    client.fetch = lambda kind, cik: {"cik": 14}
    with pytest.raises(ValueError):
        main.update_facts(client, tmp_path, dest, {13}, datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert len(pd.read_csv(dest)) == 4


def test_quarter_boundaries_use_the_source_log(tmp_path):
    (tmp_path / "manifest_insider.json").write_text('{"quarters":2,"rows":3}')
    (tmp_path / "log_insider.txt").write_text("insider 2024q1: 1 rows so far\ninsider 2024q2: 3 rows so far\n")
    pd.DataFrame({"filed": ["2024-01-01", "2024-03-31", "2024-05-01"]}).to_csv(
        tmp_path / "insider.csv.gz", index=False)
    parts, cursor = alt.cached_quarters(tmp_path)
    assert cursor == 0 and list(parts["2024q2"].filed) == ["2024-03-31", "2024-05-01"]
    (tmp_path / "log_insider.txt").write_text("insider 2024q1: 1 rows so far\n")
    with pytest.raises(ValueError):
        alt.cached_quarters(tmp_path)


def test_text_refresh_fetches_only_the_changed_pair(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    docs = [dict(accession=a, filed=f"202{i}-01-01", period="FY", doc=f"{a}.html")
            for i, a in enumerate("abc")]
    monkeypatch.setattr(alt, "ten_ks", lambda *args: docs[:2])
    downloads = []

    def get(url):
        downloads.append(url.split("/")[-1])
        return SimpleNamespace(text="profitable organization " * 1100)

    sec = SimpleNamespace(get=get)
    first = alt.text(cache, [1], "2009-01-01", 0, 1, sec)
    (cache / "manifest_text_0.json").write_text(json.dumps(first))
    downloads.clear()
    assert alt.text(tmp_path, [1], "2009-01-01", 0, 1, sec, cache)["reused"] == 2
    assert downloads == []
    monkeypatch.setattr(alt, "ten_ks", lambda *args: docs)
    update = alt.text(tmp_path, [1], "2009-01-01", 0, 1, sec, cache)
    assert sorted(downloads) == ["b.html", "c.html"]
    assert update["rows"] == 3
    assert pd.read_csv(tmp_path / "filing_text_0.csv").iloc[-1].similarity == 1.0
