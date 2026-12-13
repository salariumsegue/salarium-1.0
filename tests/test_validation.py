import json
from datetime import date, timedelta

import numpy as np
import pytest

from lab.validation import validate


def sample(n=36):
    start = date(2027, 1, 4)
    rows = []
    for i in range(n):
        day = start + timedelta(days=28 * i)
        shift = .01 if i % 2 else -.01
        rows.append(dict(as_of=day.isoformat(), entry=(day + timedelta(days=1)).isoformat(),
                         end=(day + timedelta(days=29)).isoformat(),
                         effects={"good": .05 + shift, "bad": -.04 + shift,
                                  "flat": .10, "noise": shift}))
    return rows


def test_one_look_and_no_promotion():
    rows = sample(37)
    keys = list(rows[0]["effects"])
    for n in [0, 1, 35]:
        status = validate(rows[:n], keys)
        assert status["n"] == n and status["status"] == "collecting"
        assert status["results"] == {} and not status["promotion_allowed"]
    terminal = validate(rows[:36], keys)
    assert terminal["status"] == "complete" and not terminal["promotion_allowed"]
    assert terminal == validate(rows, keys)
    assert [v["decision"] for v in terminal["results"].values()] == [
        "positive", "negative", "inconclusive", "inconclusive"]
    assert terminal["results"]["flat"]["lower"] is None
    json.dumps(terminal, allow_nan=False)


def test_family_penalty_and_autocorrelation():
    rows = sample()
    family = validate(rows, list(rows[0]["effects"]))
    for r in rows:
        r["effects"] = {"good": r["effects"]["good"]}
    single = validate(rows, ["good"])
    assert single["critical"] == pytest.approx(2.030107928)
    assert family["results"]["good"]["lower"] < single["results"]["good"]["lower"]
    for i, row in enumerate(rows):
        row["effects"]["good"] = .06 if i < 18 else .04
    assert validate(rows, ["good"])["results"]["good"]["lower"] < single["results"]["good"]["lower"]


def test_calendar_and_overlap():
    rows = sample(2)
    keys = list(rows[0]["effects"])
    calendar = list(map(str, np.busday_offset("2027-01-04", np.arange(42))))
    assert validate(rows, keys, sessions=calendar)["n"] == 2
    with pytest.raises(ValueError):
        validate(rows, keys, sessions=calendar[:7] + calendar[8:])
    for bad in [rows[::-1], rows * 2, [rows[0], dict(rows[1], entry=rows[1]["as_of"])],
                [dict(rows[0], end=rows[1]["as_of"])],
                [dict(rows[0], end="2027-02-03"), rows[1]]]:
        with pytest.raises(ValueError):
            validate(bad, keys)


@pytest.mark.parametrize("bad", [np.nan, np.inf, None, True, 2.1, "0"])
def test_incomplete_or_invalid_data_cannot_be_dropped(bad):
    rows = sample()
    keys = list(rows[0]["effects"])
    for names in [[], keys[1:], keys + keys]:
        with pytest.raises(ValueError):
            validate(rows, names)
    rows[17]["effects"]["bad"] = bad
    with pytest.raises(ValueError):
        validate(rows, keys)
