from datetime import date
import json
from unittest.mock import Mock

import pandas as pd
import pytest

from scripts.reconcile_closes import reconcile, compare


DAY = "2026-12-22"
TODAY = date(2026, 12, 23)


def bars(price, split=0):
    return pd.DataFrame({"Close": [price, 10.], "Adj Close": [5., 10.],
                         "Stock Splits": [3., split]},
                        index=pd.to_datetime([DAY, "2026-12-23"]))


def test_daily_close_on_original_basis():
    assert compare(bars(20.), DAY, 20.) == {}
    assert compare(bars(10., 2.), DAY, 20.) == {}
    assert compare(bars(40., .5), DAY, 20.) == {}
    assert compare(bars(10., 2.), DAY, 19.)["difference_on_original_basis"] == 1.
    assert compare(bars(float("nan")), DAY, 10.) is None
    assert compare(bars(10., float("nan")), DAY, 10.) is None
    assert compare(bars(10.), "2026-12-21", 10.) is None


def test_audit_pending_retry_freezes_first_result(tmp_path):
    folder = tmp_path / "observations"
    folder.mkdir()
    source = folder / (DAY + ".json")
    content = json.dumps(dict(date=DAY, closes={"A": 20., "B": 15., "C": 10.}))
    source.write_text(content)
    offline = Mock(side_effect=TimeoutError())
    assert reconcile(tmp_path, TODAY, offline)[DAY]["pending"] == ["A", "B", "C"]
    vendor = Mock(return_value=pd.concat({"A": bars(10., 2.), "B": bars(16.)}, axis=1))
    row = reconcile(tmp_path, TODAY, vendor)[DAY]
    assert row["matched"] == 1 and row["pending"] == ["C"]
    assert row["mismatches"]["B"]["daily_close"] == 16.
    vendor.return_value = pd.concat({"C": bars(10.)}, axis=1)
    row = reconcile(tmp_path, TODAY, vendor)[DAY]
    assert vendor.call_args.kwargs["tickers"] == ["C"]
    assert row["matched"] == 2 and row["pending"] == []
    assert row["mismatches"]["B"]["daily_close"] == 16.
    assert reconcile(tmp_path, TODAY, vendor)[DAY] == row
    assert vendor.call_count == 2 and source.read_text() == content
    source.write_text(content + " ")
    with pytest.raises(ValueError, match="evidence changed"):
        reconcile(tmp_path, TODAY, vendor)
