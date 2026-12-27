import json
import pandas as pd
import pytest

from scripts.check_forward_record import advance, check, digest, sha256
from scripts.audit_rd_support import aligned, summarize


def test_same_year_and_last_filing_required():
    rows = pd.DataFrame([
        ("A", "rnd", "2018-01-01", "2018-12-31", "2019-02-01", 10),
        ("A", "payout", "2018-01-01", "2018-12-31", "2019-03-03", 0),
        ("B", "rnd", "2018-01-01", "2018-12-31", "2019-02-01", 10),
        ("B", "payout", "2018-01-02", "2018-12-31", "2019-03-03", 12)
    ], columns=["ticker", "field", "start", "end", "filed", "val"])
    rows["filed"] = pd.to_datetime(rows.filed)
    res = aligned(rows)
    assert set(res.ticker) == {"A"} and set(res.val) == {10, 0}
    assert res.filed.eq(pd.Timestamp("2019-03-03")).all()


def test_rank_persistence_requires_actual_calendar_lags():
    p = pd.DataFrame(dict(ticker=list(range(50))*2, member_count=100,
                     date=pd.to_datetime(["2016-01-29"]*50 + ["2017-01-31"]*50)))
    report = summarize(p, p.ticker)
    assert report["coverage"] == .5
    assert report["rho_1m"] is None and report["rho_12m"] == 1


def test_independent_clock_and_forecast_chain(tmp_path):
    stamp = "2026-12-24"
    assert advance(stamp, 1) == "2026-12-28"
    assert advance(stamp, 21) == "2027-01-27"
    def write(path, data):
        path = tmp_path / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        return path
    source = write(f"research_ledger/signals/{stamp}.json", {})
    pred = write(f"study_ledger/v2/forecasts/{stamp}.json",
                 dict(as_of=stamp, parent=None, lock="v2", source=digest(source), test=True))
    write("web/public/data/study.json",
          dict(date=stamp, forecasts=1, settled=0, hash=digest(pred), lock="v2",
               outcome_hash=sha256(b"").hexdigest(), validation=dict(n=0, required=36)))
    assert check(tmp_path, stamp)["next_validation_end"] == "2027-01-27"
    second = "2026-12-29"
    s2 = write(f"research_ledger/signals/{second}.json", {})
    p2 = write(f"study_ledger/v2/forecasts/{second}.json",
               dict(as_of=second, parent=digest(pred), lock="v2", source=digest(s2), test=False))
    write("web/public/data/study.json",
          dict(date=second, forecasts=2, settled=0, hash=digest(p2), lock="v2",
               outcome_hash=sha256(b"").hexdigest(), validation=dict(n=0, required=36)))
    assert check(tmp_path, second)["missing_sessions"] == ["2026-12-28"]
    source.write_text("changed")
    with pytest.raises(ValueError, match="chain broken"):
        check(tmp_path, second)
