import pytest
from scripts.audit_ai_exposure import bounds, target


def test_unreachable_cap_and_cushion():
    assert target(100, 100) == pytest.approx(.66)
    assert target(80, 100) == pytest.approx(.075)
    assert target(78, 100) == pytest.approx(0)
    assert target(80, 100, .90) == target(80, 100)
    with pytest.raises(ValueError):
        target(101, 100)


def test_peak_is_not_reset_and_partial_month_is_excluded():
    rows = [dict(date=f"2026-0{i}-30", ai_buildout=x, ai_buildout_full=x)
            for i, x in enumerate([110000, 90000, 111000], start=3)]
    path = bounds(rows, "2026-05-12", .75)
    assert len(path) == 2
    assert path[-1]["max_target"] == pytest.approx(target(90, 110))
    assert target(90, 115) < path[-1]["max_target"]
