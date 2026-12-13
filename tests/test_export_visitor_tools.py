from datetime import datetime, timezone

import numpy as np
import pandas as pd

import scripts.export_visitor_tools as tools
from src.research.feature_policy import CORE_TECHNICAL_FEATURES


class ConstantModel:
    def predict(self, x):
        return x["momentum_20d"].to_numpy()


def fake_bundle():
    columns = list(CORE_TECHNICAL_FEATURES)
    return {
        "model": ConstantModel(),
        "feature_columns": columns,
        "lower_bounds": {c: -1e9 for c in columns},
        "upper_bounds": {c: 1e9 for c in columns},
    }


def panel_for(dates, tickers):
    rows = []
    for i, date in enumerate(dates):
        for j, ticker in enumerate(tickers):
            row = {"date": date, "ticker": ticker}
            for feature in CORE_TECHNICAL_FEATURES:
                row[feature] = 0.0
            row["momentum_20d"] = float(j - i)
            row["volatility_20d"] = 0.02
            rows.append(row)
    return pd.DataFrame(rows)


def test_weekly_grid_takes_every_fifth_session_from_start():
    sessions = pd.bdate_range("2020-12-28", periods=30)
    grid = tools.weekly_grid(sessions, start="2021-01-04", step=5)
    assert grid[0] == pd.Timestamp("2021-01-04")
    assert all((b - a).days == 7 for a, b in zip(grid[:-1], grid[1:]))


def test_session_calendar_requires_coverage():
    history = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-02"] * 3 + ["2024-01-03"]),
            "ticker": ["A", "B", "C", "A"],
        }
    )
    assert list(tools.session_calendar(history, expected=3, coverage=0.9)) == [pd.Timestamp("2024-01-02")]


def test_ticker_file_name_is_path_safe():
    assert tools.ticker_file_name("BRK.B") == "BRK-B.json"
    assert tools.ticker_file_name("../x") == "---X.json"


def test_frozen_ledger_is_append_only_and_starts_after_training_end():
    dates = pd.bdate_range("2026-06-08", periods=6)
    panel = panel_for(dates, ["AAA", "BBB", "CCC"])
    training_end = pd.Timestamp("2026-06-10")
    first = tools.append_frozen_ledger(
        pd.DataFrame(),
        panel=panel,
        sessions=pd.DatetimeIndex(dates[:4]),
        bundle=fake_bundle(),
        training_end=training_end,
        now=datetime(2026, 6, 20, tzinfo=timezone.utc),
    )
    assert first["date"].min() > training_end
    assert set(first["mode"]) == {"backfill"}
    snapshot = first.copy()
    second = tools.append_frozen_ledger(
        first,
        panel=panel,
        sessions=pd.DatetimeIndex(dates),
        bundle=fake_bundle(),
        training_end=training_end,
        now=datetime(2026, 6, 16, tzinfo=timezone.utc),
    )
    pd.testing.assert_frame_equal(second.iloc[: len(snapshot)].reset_index(drop=True), snapshot.reset_index(drop=True))
    assert second["date"].nunique() == 3
    assert set(second.iloc[len(snapshot):]["mode"]) == {"live"}
    top = second.loc[second["date"].eq(dates[-1])].sort_values("rank")
    assert top["ticker"].iloc[0] == "CCC"


def test_forward_returns_use_later_closes_only():
    sessions = pd.bdate_range("2024-01-01", periods=4)
    prices = pd.DataFrame({"A": [1.0, 2.0, 4.0, 8.0]}, index=sessions)
    fwd = tools.forward_returns(prices, pd.DatetimeIndex(sessions), 1)
    assert fwd["A"].iloc[0] == 1.0
    assert np.isnan(fwd["A"].iloc[-1])
