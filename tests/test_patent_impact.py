import json
from pathlib import Path

import pytest

from innovation.citations import pilot


def test_citation_pilot_exclusions_and_recompute():
    data = json.loads(Path("innovation/evidence.json").read_text())["patents"]
    r = pilot(data)
    assert r["matched"] == len(r["omit"]) == 9 and not r["promotion"]
    assert r["spearman"]["citations"] == pytest.approx(0, abs=1e-10)
    data["issuers"]["IBM"]["rd_2015_usd"] = None
    reduced = pilot(data)
    assert "IBM" not in reduced["issuers"]
    assert reduced["spearman"] == pytest.approx(r["omit"]["IBM"])
