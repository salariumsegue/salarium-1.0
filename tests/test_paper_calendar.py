from datetime import datetime
import pytest
from scripts.paper_calendar import expected, inspect, require_contiguous_advance


def test_target_tracks_exchange_date():
    assert expected(datetime.fromisoformat("2026-12-15T02:45:00+00:00")) == "2026-12-14"
    assert expected(datetime.fromisoformat("2026-12-14T19:00:00+00:00")) == "2026-12-11"
    assert expected(datetime.fromisoformat("2026-11-26T23:30:00+00:00")) == "2026-11-25"
    assert expected(datetime.fromisoformat("2026-11-27T23:30:00+00:00")) == "2026-11-27"
    with pytest.raises(ValueError):
        expected(datetime.fromisoformat("2029-01-03T22:00:00+00:00"))


def test_gap_is_disclosed_without_synthetic_marks():
    rows = [{"date":"2026-10-06"},{"date":"2026-12-11"}]
    book = dict(benchmark=rows, portfolios=[dict(observations=rows[:]) for _ in range(4)],
                launch_date=rows[0]["date"], signal_date=rows[-1]["date"])
    missing = inspect(book, "2026-12-14")
    assert len(missing) == 46 and len(rows) == 2
    assert "2026-11-26" not in missing and "2026-11-27" in missing
    book["portfolios"][0]["observations"].pop()
    with pytest.raises(ValueError):
        inspect(book, "2026-12-14")


def test_no_new_session_can_be_skipped():
    require_contiguous_advance("2026-12-22", "2026-12-23")
    require_contiguous_advance("2026-12-23", "2026-12-24")
    require_contiguous_advance("2026-12-24", "2026-12-28")
    require_contiguous_advance("2026-12-28", "2026-12-28")
    with pytest.raises(ValueError, match="Unpublished session 2026-12-23"):
        require_contiguous_advance("2026-12-22", "2026-12-24")
