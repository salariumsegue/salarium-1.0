"""AI Compute Build-out research sleeve.

Pure, network-free logic for the frozen protocol in
``configs/ai_buildout_research.json``: point-in-time SIC membership,
eligibility, 12-1 momentum, portfolio construction and a daily simulation.
Every decision at a rebalance date uses information through the prior session.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from src.backtesting.crisis_diversifier import (
    annualized_return,
    max_drawdown,
    maximum_underwater_days,
    paired_bootstrap,
    sharpe_ratio,
    sortino_ratio,
)
from src.backtesting.risk_controls import select_buffered_holdings
from src.multi_portfolio import target_weights

TRADING_DAYS = 252.0


# --------------------------------------------------------------------------
# Universe
# --------------------------------------------------------------------------


def sic_bucket_map(buckets: Mapping[str, Sequence[int]]) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for bucket, codes in buckets.items():
        for code in codes:
            code = int(code)
            if code in mapping:
                raise ValueError(f"SIC {code} is assigned to two buckets")
            mapping[code] = bucket
    return mapping


def membership_on(
    sic_history: pd.DataFrame,
    date: pd.Timestamp,
    bucket_by_sic: Mapping[int, str],
) -> dict[str, str]:
    """Bucket for each ticker using the latest filing strictly before ``date``."""
    frame = sic_history.loc[
        (pd.to_datetime(sic_history["filing_date"]) < pd.Timestamp(date)) & sic_history["sic"].notna()
    ]
    if frame.empty:
        return {}
    latest = (
        frame.assign(filing_date=pd.to_datetime(frame["filing_date"]))
        .sort_values(["ticker", "filing_date"])
        .groupby("ticker", sort=True)
        .tail(1)
    )
    output: dict[str, str] = {}
    for ticker, sic in zip(latest["ticker"], latest["sic"]):
        if pd.isna(sic):
            continue
        bucket = bucket_by_sic.get(int(sic))
        if bucket:
            output[str(ticker)] = bucket
    return output


def wide_panels(prices: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Adjusted close, raw close and dollar volume as date x ticker panels."""
    frame = prices.copy()
    frame["date"] = pd.to_datetime(frame["date"])
    adjusted_column = "adj_close" if "adj_close" in frame.columns else "close"
    adjusted = frame.pivot_table(index="date", columns="ticker", values=adjusted_column, aggfunc="last").sort_index()
    raw = frame.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").sort_index()
    volume = frame.pivot_table(index="date", columns="ticker", values="volume", aggfunc="last").sort_index()
    raw = raw.reindex(index=adjusted.index, columns=adjusted.columns)
    volume = volume.reindex(index=adjusted.index, columns=adjusted.columns)
    return adjusted, raw, raw * volume


def eligible_scores(
    *,
    adjusted: pd.DataFrame,
    raw_close: pd.DataFrame,
    dollar_volume: pd.DataFrame,
    members: Mapping[str, str],
    signal_position: int,
    universe_config: Mapping[str, Any],
    momentum_config: Mapping[str, Any],
    model_scores: pd.Series | None = None,
    use_model_score: bool = True,
) -> pd.DataFrame:
    """Rank eligible members using rows up to ``signal_position`` inclusive.

    ``model_scores`` holds the Salarium out-of-sample score for each ticker on
    the signal date; when given, only tickers scored that day are eligible
    (the point-in-time model universe). The ranking score is the model score,
    or 12-1 momentum when ``use_model_score`` is false.
    """
    lookback = int(momentum_config["lookback_sessions"])
    skip = int(momentum_config["skip_sessions"])
    minimum_history = int(universe_config["minimum_history_sessions"])
    dv_lookback = int(universe_config["dollar_volume_lookback_sessions"])
    if signal_position < lookback:
        return pd.DataFrame(columns=["ticker", "bucket", "score"])

    tickers = [ticker for ticker in members if ticker in adjusted.columns]
    if model_scores is not None:
        tickers = [ticker for ticker in tickers if ticker in model_scores.index]
    if not tickers:
        return pd.DataFrame(columns=["ticker", "bucket", "score"])
    history = adjusted.iloc[: signal_position + 1][tickers]
    counts = history.notna().sum()
    last_price = raw_close.iloc[signal_position][tickers]
    median_dv = dollar_volume.iloc[max(0, signal_position - dv_lookback + 1) : signal_position + 1][tickers].median()
    recent = adjusted.iloc[signal_position - skip][tickers]
    past = adjusted.iloc[signal_position - lookback][tickers]
    momentum = recent / past - 1.0

    frame = pd.DataFrame(
        {
            "ticker": tickers,
            "bucket": [members[t] for t in tickers],
            "score": (
                model_scores.reindex(tickers).to_numpy(dtype=float)
                if model_scores is not None and use_model_score
                else momentum.to_numpy(dtype=float)
            ),
            "momentum": momentum.to_numpy(dtype=float),
            "history": counts.to_numpy(dtype=float),
            "price": last_price.to_numpy(dtype=float),
            "median_dollar_volume": median_dv.to_numpy(dtype=float),
        }
    )
    mask = (
        np.isfinite(frame["score"])
        & np.isfinite(frame["momentum"])
        & (frame["history"] >= minimum_history)
        & (frame["price"] >= float(universe_config["minimum_price"]))
        & (frame["median_dollar_volume"] >= float(universe_config["minimum_median_dollar_volume"]))
    )
    return frame.loc[mask].sort_values(["score", "ticker"], ascending=[False, True]).reset_index(drop=True)


# --------------------------------------------------------------------------
# Weights
# --------------------------------------------------------------------------


def apply_group_caps(
    weights: Mapping[str, float],
    groups: Mapping[str, str],
    *,
    max_group: float,
    max_single: float,
    iterations: int = 200,
) -> dict[str, float]:
    """Cap each group and each name, redistributing excess pro rata to names with room."""
    names = list(weights)
    w = np.asarray([max(float(weights[n]), 0.0) for n in names], dtype=float)
    if w.sum() <= 0:
        raise ValueError("weights must have positive mass")
    w /= w.sum()
    labels = np.asarray([groups[n] for n in names])
    unique = sorted(set(labels))
    if len(unique) * max_group < 1.0 - 1e-12:
        # Infeasible group cap: fall back to the tightest feasible cap.
        max_group = 1.0 / len(unique)
    for _ in range(iterations):
        changed = False
        for label in unique:
            mask = labels == label
            total = float(w[mask].sum())
            if total > max_group + 1e-12:
                w[mask] *= max_group / total
                changed = True
        over = w > max_single + 1e-12
        if over.any():
            w[over] = max_single
            changed = True
        deficit = 1.0 - float(w.sum())
        if deficit > 1e-12:
            group_room = {
                label: max(max_group - float(w[labels == label].sum()), 0.0) for label in unique
            }
            room = np.asarray(
                [min(max_single - w[i], group_room[labels[i]]) for i in range(len(w))],
                dtype=float,
            )
            room = np.clip(room, 0.0, None)
            if room.sum() <= 1e-15:
                break
            w += min(deficit, float(room.sum())) * room / room.sum()
            changed = True
        if not changed:
            break
    w /= w.sum()
    return {name: float(value) for name, value in zip(names, w)}


def construct_base_weights(
    *,
    ranked: pd.DataFrame,
    previous_holdings: Sequence[str],
    daily_returns: pd.DataFrame,
    signal_date: pd.Timestamp,
    portfolio_config: Mapping[str, Any],
) -> tuple[dict[str, float], dict[str, Any]]:
    import scripts.evaluate_covariance_portfolio_leverage as cov
    import scripts.evaluate_signal_aware_covariance as signal_aware

    top_n = int(portfolio_config["top_n"])
    max_weight = float(portfolio_config["maximum_stock_weight"])
    holdings = select_buffered_holdings(
        ranked["ticker"].tolist(),
        list(previous_holdings),
        top_n=top_n,
        buffer_rank=int(portfolio_config["buffer_rank"]),
    )
    if len(holdings) * max_weight < 1.0 - 1e-12:
        max_weight = 1.0 / len(holdings)
    indexed = ranked.set_index("ticker")
    window = daily_returns.loc[:signal_date, holdings].tail(20)
    current_volatility = window.std(ddof=0).fillna(window.std(ddof=0).mean()).fillna(0.02)

    covariance = sigmas = None
    reason = "ok"
    try:
        covariance, sigmas, *_ = cov.covariance_and_stats(
            daily_returns=daily_returns,
            holdings=holdings,
            rebalance_date=signal_date,
            lookback=int(portfolio_config["covariance_lookback_sessions"]),
            minimum_coverage=float(portfolio_config["minimum_covariance_coverage"]),
        )
    except RuntimeError as exc:
        reason = str(exc)
    risk_weights, fallback, optimizer_reason = cov.optimize_weights(
        constructor=str(portfolio_config["risk_anchor"]),
        holdings=holdings,
        current_volatility=current_volatility,
        covariance=covariance,
        sigmas=sigmas,
        max_weight=max_weight,
    )
    alpha_weights, _ = signal_aware.signal_weights(
        holdings=holdings,
        ranked=ranked,
        max_weight=max_weight,
        score_clip=float(portfolio_config["score_clip"]),
        temperature=float(portfolio_config["signal_temperature"]),
    )
    blended = signal_aware.blend_weights(
        risk_weights=risk_weights,
        alpha_weights=alpha_weights,
        signal_blend=float(portfolio_config["signal_blend"]),
        max_weight=max_weight,
    )
    capped = apply_group_caps(
        blended,
        {t: str(indexed.loc[t, "bucket"]) for t in holdings},
        max_group=float(portfolio_config["maximum_bucket_weight"]),
        max_single=max_weight,
    )
    return capped, {
        "optimizer_fallback": bool(fallback or covariance is None),
        "optimizer_reason": optimizer_reason if fallback else reason,
    }


# --------------------------------------------------------------------------
# Simulation
# --------------------------------------------------------------------------


def _governed_weights(base: Mapping[str, float], nav: float, peak: float, baseline: float, controller: bool) -> dict[str, float]:
    policy = {"controller": controller, "oil_budget": 0}
    return target_weights(dict(base), policy, nav, peak, baseline=baseline)


def simulate(
    *,
    config: Mapping[str, Any],
    prices: pd.DataFrame,
    sic_history: pd.DataFrame,
    variant: Mapping[str, Any],
    model_scores: pd.DataFrame | None = None,
    cost_bps: float | None = None,
    end_date: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Daily NAV path and rebalance log for one variant."""
    universe_config = config["universe"]
    signal_config = config["signal"]
    portfolio_config = config["portfolio"]
    cash = str(portfolio_config["cash_proxy"])
    cost_rate = float(portfolio_config["transaction_cost_bps"] if cost_bps is None else cost_bps) / 10000.0
    rebalance_every = int(portfolio_config["rebalance_sessions"])
    baseline = float(portfolio_config["baseline_equity_exposure"])
    controller = bool(portfolio_config["drawdown_controller"]["enabled"])
    bucket_by_sic = sic_bucket_map(universe_config["buckets"])

    adjusted, raw_close, dollar_volume = wide_panels(prices)
    if cash not in adjusted.columns:
        raise ValueError(f"Cash proxy {cash} missing from prices")
    daily_returns = adjusted.pct_change(fill_method=None)
    calendar = adjusted.index[adjusted.index >= pd.Timestamp(config["window"]["evaluation_start"])]
    end_date = end_date or config["window"].get("evaluation_end")
    if end_date is not None:
        calendar = calendar[calendar <= pd.Timestamp(end_date)]
    scores_by_date: dict[pd.Timestamp, pd.Series] = {}
    if model_scores is not None:
        frame = model_scores.assign(date=pd.to_datetime(model_scores["date"]))
        scores_by_date = {
            pd.Timestamp(date): group.set_index("ticker")["score"].astype(float)
            for date, group in frame.groupby("date", sort=True)
        }
    if len(calendar) < 2:
        raise ValueError("Evaluation window is empty")
    position_of = {date: i for i, date in enumerate(adjusted.index)}

    nav = 1.0
    peak = 1.0
    weights: dict[str, float] = {}
    previous_holdings: list[str] = []
    daily_rows: list[dict[str, Any]] = []
    rebalance_rows: list[dict[str, Any]] = []

    for step, date in enumerate(calendar):
        position = position_of[date]
        # 1. Earn today's return on yesterday's weights.
        day_return = 0.0
        if weights:
            todays = daily_returns.iloc[position]
            asset_returns = {a: float(todays.get(a, 0.0)) if np.isfinite(todays.get(a, np.nan)) else 0.0 for a in weights}
            day_return = sum(weights[a] * asset_returns[a] for a in weights)
            grown = {a: weights[a] * (1.0 + asset_returns[a]) for a in weights}
            total = sum(grown.values())
            weights = {a: v / total for a, v in grown.items()} if total > 0 else {}
        nav *= 1.0 + day_return
        peak = max(peak, nav)
        cost = 0.0

        # 2. Rebalance at today's close using information through yesterday.
        if step % rebalance_every == 0:
            signal_position = position - int(signal_config["information_lag_sessions"])
            signal_date = adjusted.index[signal_position]
            members = membership_on(sic_history, date, bucket_by_sic)
            ranked = eligible_scores(
                adjusted=adjusted,
                raw_close=raw_close,
                dollar_volume=dollar_volume,
                members=members,
                signal_position=signal_position,
                universe_config=universe_config,
                momentum_config=signal_config["momentum_check"],
                model_scores=(
                    scores_by_date.get(pd.Timestamp(signal_date), pd.Series(dtype=float))
                    if model_scores is not None
                    else None
                ),
                use_model_score=variant.get("signal", "model") == "model",
            )
            diagnostics: dict[str, Any] = {}
            if ranked.empty:
                base: dict[str, float] = {}
            elif variant["selection"] == "all_equal":
                base = {t: 1.0 / len(ranked) for t in ranked["ticker"]}
            else:
                base, diagnostics = construct_base_weights(
                    ranked=ranked,
                    previous_holdings=previous_holdings,
                    daily_returns=daily_returns,
                    signal_date=signal_date,
                    portfolio_config=portfolio_config,
                )
            if not base:
                target = {cash: 1.0}
            elif variant["exposure"] == "full":
                target = dict(base)
            else:
                target = _governed_weights(base, nav, peak, baseline, controller)
            target = {a: w for a, w in target.items() if w > 1e-12}
            assets = set(target) | set(weights)
            turnover = sum(abs(target.get(a, 0.0) - weights.get(a, 0.0)) for a in assets)
            cost = cost_rate * turnover
            nav *= 1.0 - cost
            day_return = (1.0 + day_return) * (1.0 - cost) - 1.0
            weights = target
            previous_holdings = [t for t in base]
            buckets = ranked.set_index("ticker")["bucket"] if not ranked.empty else pd.Series(dtype=str)
            rebalance_rows.append(
                {
                    "date": date,
                    "signal_date": signal_date,
                    "members": len(members),
                    "eligible": len(ranked),
                    "holdings": ",".join(sorted(base)),
                    "equity_exposure": float(sum(w for a, w in target.items() if a != cash)),
                    "turnover": turnover,
                    "cost": cost,
                    "bucket_weights": {
                        b: round(float(sum(w for t, w in target.items() if t != cash and buckets.get(t) == b)), 6)
                        for b in sorted(set(buckets.get(t) for t in base))
                    }
                    if variant["selection"] != "all_equal"
                    else {},
                    **diagnostics,
                }
            )
        daily_rows.append(
            {
                "date": date,
                "return": day_return,
                "nav": nav,
                "drawdown": nav / peak - 1.0,
                "equity_exposure": float(sum(w for a, w in weights.items() if a != cash)),
            }
        )
    return pd.DataFrame(daily_rows), pd.DataFrame(rebalance_rows)


def benchmark_path(prices: pd.DataFrame, ticker: str, calendar: Sequence[pd.Timestamp]) -> pd.DataFrame:
    adjusted, _, _ = wide_panels(prices.loc[prices["ticker"] == ticker])
    returns = adjusted[ticker].pct_change(fill_method=None).reindex(pd.DatetimeIndex(calendar)).fillna(0.0)
    returns.iloc[0] = 0.0
    nav = (1.0 + returns).cumprod()
    return pd.DataFrame({"date": list(calendar), "return": returns.to_numpy(), "nav": nav.to_numpy(), "drawdown": (nav / nav.cummax() - 1.0).to_numpy()})


# --------------------------------------------------------------------------
# Metrics and gates
# --------------------------------------------------------------------------


def summarize(daily: pd.DataFrame) -> dict[str, float]:
    returns = pd.to_numeric(daily["return"], errors="coerce")
    dates = pd.to_datetime(daily["date"])
    monthly = (1.0 + returns.set_axis(dates)).resample("ME").prod() - 1.0
    return {
        "start": str(dates.min().date()),
        "end": str(dates.max().date()),
        "annualized_return": annualized_return(returns, TRADING_DAYS),
        "annualized_volatility": float(returns.std(ddof=1) * math.sqrt(TRADING_DAYS)),
        "sharpe": sharpe_ratio(returns, TRADING_DAYS),
        "sortino": sortino_ratio(returns, TRADING_DAYS),
        "max_drawdown": max_drawdown(returns),
        "worst_month": float(monthly.min()),
        "maximum_underwater_days": int(maximum_underwater_days(dates.reset_index(drop=True), returns.reset_index(drop=True))),
        "total_return": float((1.0 + returns).prod() - 1.0),
    }


def yearly_returns(daily: pd.DataFrame) -> dict[int, float]:
    frame = daily.assign(year=pd.to_datetime(daily["date"]).dt.year)
    return {int(year): float((1.0 + group["return"]).prod() - 1.0) for year, group in frame.groupby("year")}


def period_returns(daily: pd.DataFrame, boundaries: Sequence[pd.Timestamp]) -> pd.Series:
    """Compound daily returns into (boundary_i, boundary_{i+1}] periods, labelled by the start."""
    series = pd.Series(daily["return"].to_numpy(dtype=float), index=pd.to_datetime(daily["date"]))
    nav = (1.0 + series).cumprod()
    points = nav.reindex(pd.DatetimeIndex(boundaries), method="ffill").dropna()
    return (points.shift(-1) / points - 1.0).dropna()


def evaluate_gates(
    *,
    gates: Mapping[str, Any],
    strategy: Mapping[str, Any],
    benchmark: Mapping[str, Any],
    equal_weight: Mapping[str, Any],
    strategy_holdout: Mapping[str, Any],
    benchmark_holdout: Mapping[str, Any],
    strategy_stress: Mapping[str, Any],
    years_beating: int,
    core_correlation: float,
    half_mix_sharpe: float,
    core_sharpe: float,
) -> list[dict[str, Any]]:
    results = [
        {
            "gate": "Higher Sharpe than SMH, full period",
            "value": strategy["sharpe"] - benchmark["sharpe"],
            "threshold": "> 0",
            "passed": strategy["sharpe"] > benchmark["sharpe"],
        },
        {
            "gate": "Higher Sharpe than SMH, 2024-2026 holdout",
            "value": strategy_holdout["sharpe"] - benchmark_holdout["sharpe"],
            "threshold": "> 0",
            "passed": strategy_holdout["sharpe"] > benchmark_holdout["sharpe"],
        },
        {
            "gate": "Selection beats the equal-weight AI universe",
            "value": strategy["sharpe"] - equal_weight["sharpe"],
            "threshold": f">= {gates['minimum_sharpe_delta_vs_equal_weight_universe']}",
            "passed": strategy["sharpe"] - equal_weight["sharpe"] >= float(gates["minimum_sharpe_delta_vs_equal_weight_universe"]),
        },
        {
            "gate": "Maximum drawdown floor",
            "value": strategy["max_drawdown"],
            "threshold": f">= {gates['maximum_drawdown_floor']}",
            "passed": strategy["max_drawdown"] >= float(gates["maximum_drawdown_floor"]),
        },
        {
            "gate": "Drawdown no worse than SMH",
            "value": strategy["max_drawdown"] - benchmark["max_drawdown"],
            "threshold": ">= 0",
            "passed": strategy["max_drawdown"] >= benchmark["max_drawdown"],
        },
        {
            "gate": "Calendar years beating SMH",
            "value": years_beating,
            "threshold": f">= {gates['minimum_years_beating_primary_benchmark']}",
            "passed": years_beating >= int(gates["minimum_years_beating_primary_benchmark"]),
        },
        {
            "gate": f"Higher Sharpe than SMH at {gates['beats_primary_benchmark_sharpe_at_stress_bps']:.0f} bps costs",
            "value": strategy_stress["sharpe"] - benchmark["sharpe"],
            "threshold": "> 0",
            "passed": strategy_stress["sharpe"] > benchmark["sharpe"],
        },
        {
            "gate": "Adds information beyond Core",
            "value": core_correlation,
            "threshold": f"correlation < {gates['maximum_correlation_with_core']} or 50/50 mix Sharpe > Core",
            "passed": bool(core_correlation < float(gates["maximum_correlation_with_core"]) or half_mix_sharpe > core_sharpe),
        },
    ]
    for row in results:
        row["value"] = float(row["value"]) if row["value"] is not None else float("nan")
        row["passed"] = bool(row["passed"])
    return results


__all__ = [
    "apply_group_caps",
    "benchmark_path",
    "construct_base_weights",
    "eligible_scores",
    "evaluate_gates",
    "membership_on",
    "paired_bootstrap",
    "period_returns",
    "sic_bucket_map",
    "simulate",
    "summarize",
    "wide_panels",
    "yearly_returns",
]
