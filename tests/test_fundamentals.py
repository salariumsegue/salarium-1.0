import io
import json
from urllib.error import HTTPError

import pytest

from lab import fundamentals as f


def payload(cik):
    common = dict(end="2025-12-31", filed="2026-02-01", form="10-K", fp="FY",
                  accn="0000000001-26-000005")
    gaap = {}
    for tag, amount in zip(f.TAGS, [100, 40, 8]):
        row = dict(common, val=amount)
        if tag == "NetIncomeLoss":
            row["start"] = "2025-01-01"
        gaap[tag] = {"units": {"USD": [row]}}
    return {"cik": cik, "facts": {"us-gaap": gaap}}


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "SEED", tmp_path/"seed.json")
    monkeypatch.setattr(f, "CACHE", tmp_path/"cache.json")
    row = f.facts(payload(1), 1)
    f.write(f.SEED, dict(issuers={"A":1,"B":2,"C":3},
                         records={"A":row, "B":[*row[:3],100,65,-3]}))


def test_require_same_filing_and_full_year():
    p = payload(1)
    assert f.facts(p, 1)[3:] == [100,40,8]
    with pytest.raises(ValueError):
        f.facts(p, 3)
    income = p["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"][0]
    income["start"] = "2025-10-01"
    assert f.facts(p, 1) is None
    income.update(start="2025-01-01", accn="0000000001-26-000006")
    assert f.facts(p, 1) is None


def test_rank_and_cutoff(files):
    assert not f.quality("ABC","2026-02-01")["scores"]
    result = f.quality("ABC", "2026-02-02")
    assert result["scores"] == {"A":.5,"B":-.5}
    assert result["coverage"] == 2 and result["eligible"] == 3
    assert f.quality("AB","2028-01-01")["coverage"] == 0
    f.CACHE.write_text("broken")
    assert f.quality("AB","2026-02-02")["coverage"] == 0


def test_rotation_throttle_and_offline(files, monkeypatch):
    calls, pauses = [], []
    def fetch(req, timeout):
        calls.append(req.full_url)
        return io.BytesIO(json.dumps(payload(int(req.full_url[-15:-5]))).encode())
    monkeypatch.setattr(f, "BATCH", 2)
    def run(day, agent="test"):
        return f.refresh(agent, day, fetch, pauses.append)
    assert run("2026-02-03","")["updated"] == 0 and not calls
    assert run("2026-02-03")["updated"] == 2 and pauses == [.4]
    assert run("2026-02-04")["updated"] == 2
    assert "CIK0000000003" in calls[2]
    assert f.quality("ABC","2026-02-03")["coverage"] == 2
    assert f.quality("ABC","2026-02-04")["coverage"] == 3

    def blocked(req, timeout):
        raise HTTPError(req.full_url, 429, "throttle", {}, None)
    assert f.refresh("test", "2026-02-05", blocked)["attempted"] == 1
    assert f.quality("ABC","2026-02-05")["coverage"] == 3


def test_real_archive():
    seed = json.loads(f.SEED.read_text())
    result = f.quality(seed["issuers"], "2026-12-11")
    assert result["coverage"] >= 300
    assert result["evidence"]["AAPL"]["filed"] < "2026-12-11"
