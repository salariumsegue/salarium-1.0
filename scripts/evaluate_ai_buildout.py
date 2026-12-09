"""Evaluate the frozen AI Compute Build-out protocol and write results/ai_buildout."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtesting.crisis_diversifier import sharpe_ratio
from src.research.ai_buildout import (
    benchmark_path,
    evaluate_gates,
    paired_bootstrap,
    period_returns,
    simulate,
    summarize,
    yearly_returns,
)


def load_core(config: dict, calendar: pd.DatetimeIndex) -> pd.Series:
    comparators = config["comparators"]
    frame = pd.read_csv(ROOT / comparators["core_source"])
    frame = frame.loc[
        (frame["base_policy"] == comparators["core_base_policy"])
        & (frame["exposure_policy"] == comparators["core_exposure_policy"])
    ].copy()
    frame["rebalance_date"] = pd.to_datetime(frame["rebalance_date"])
    return frame.set_index("rebalance_date")["net_return"].sort_index()


def subset(daily: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    return daily.loc[pd.to_datetime(daily["date"]).dt.year.isin(years)].reset_index(drop=True)


def git_commit() -> str:
    import subprocess

    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def write_website_artifact(summary: dict, combined: pd.DataFrame, config: dict, path: Path) -> None:
    keys = [v["key"] for v in config["comparators"]["variants"]] + list(config["comparators"]["benchmarks"])
    monthly = combined.assign(date=pd.to_datetime(combined["date"])).set_index("date").resample("ME").last()
    series = [
        {"date": str(index.date()), **{key: round(float(row[key]) * 100000, 2) for key in keys}}
        for index, row in monthly.iterrows()
    ]
    labels = {v["key"]: v["label"] for v in config["comparators"]["variants"]}
    labels.update({"SMH": "SMH (semiconductor ETF)", "QQQ": "QQQ (Nasdaq-100)", "SPY": "SPY (S&P 500)"})
    artifact = {
        "schema_version": "1.0",
        "title": summary["title"],
        "generated_at": summary["generated_at"],
        "verdict": summary["verdict"],
        "promotion": summary["promotion"],
        "hypothesis": config["experiment"]["hypothesis"],
        "thesis_source": config["experiment"]["thesis_source"],
        "frozen_at_utc": config["experiment"]["frozen_at_utc"],
        "period": {"start": summary["metrics"]["ai_buildout"]["start"], "end": summary["metrics"]["ai_buildout"]["end"]},
        "labels": labels,
        "metrics": {key: summary["metrics"][key] for key in keys},
        "holdout": {key: summary["development_holdout"][key]["holdout"] for key in keys},
        "development": {key: summary["development_holdout"][key]["development"] for key in keys},
        "calendar_year_returns": {key: summary["calendar_year_returns"][key] for key in keys},
        "stress_costs": summary["stress_costs"],
        "core_comparison": summary["core_comparison"],
        "bootstrap_vs_smh": summary["bootstrap_vs_primary_benchmark"],
        "gates": summary["gates"],
        "universe": summary["universe"],
        "portfolio": summary["portfolio"],
        "buckets": {name: codes for name, codes in config["universe"]["buckets"].items()},
        "rules": {
            "top_n": config["portfolio"]["top_n"],
            "buffer_rank": config["portfolio"]["buffer_rank"],
            "rebalance_sessions": config["portfolio"]["rebalance_sessions"],
            "signal_blend": config["portfolio"]["signal_blend"],
            "maximum_stock_weight": config["portfolio"]["maximum_stock_weight"],
            "maximum_bucket_weight": config["portfolio"]["maximum_bucket_weight"],
            "baseline_equity_exposure": config["portfolio"]["baseline_equity_exposure"],
            "transaction_cost_bps": config["portfolio"]["transaction_cost_bps"],
        },
        "limitations": summary["limitations"],
        "monthly_value_of_100k": series,
        "provenance": {"config_sha256": summary["config_sha256"], "git_commit": git_commit(), "config_path": "configs/ai_buildout_research.json"},
        "paper_only": True,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(artifact, indent=2, default=str) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/ai_buildout_research.json")
    parser.add_argument("--data-directory", default="data/ai_buildout")
    parser.add_argument("--output-directory", default="results/ai_buildout")
    parser.add_argument("--website-output", default="web/public/data/ai_buildout_research.json")
    args = parser.parse_args()

    config_path = ROOT / args.config
    config = json.loads(config_path.read_text())
    if not config["experiment"]["protocol_frozen_before_evaluation"]:
        raise ValueError("Protocol must be frozen before evaluation")
    data = ROOT / args.data_directory
    sic_history = pd.read_csv(data / "sic_history.csv")
    prices = pd.read_csv(data / "prices.csv.gz")
    model_scores = pd.read_csv(ROOT / config["signal"]["score_source"])
    output = ROOT / args.output_directory
    output.mkdir(parents=True, exist_ok=True)

    paths: dict[str, pd.DataFrame] = {}
    logs: dict[str, pd.DataFrame] = {}
    for variant in config["comparators"]["variants"]:
        print("Simulating", variant["key"], flush=True)
        paths[variant["key"]], logs[variant["key"]] = simulate(
            config=config, prices=prices, sic_history=sic_history, variant=variant, model_scores=model_scores
        )
    primary = config["comparators"]["variants"][0]
    stress = {}
    for bps in config["portfolio"]["cost_stress_bps"]:
        stress[bps], _ = simulate(
            config=config, prices=prices, sic_history=sic_history, variant=primary, model_scores=model_scores, cost_bps=bps
        )

    calendar = pd.DatetimeIndex(paths[primary["key"]]["date"])
    for ticker in config["comparators"]["benchmarks"]:
        paths[ticker] = benchmark_path(prices, ticker, calendar)

    summaries = {key: summarize(path) for key, path in paths.items()}
    holdout_years = list(config["window"]["holdout_years"])
    development_years = list(config["window"]["development_years"])
    split = {
        key: {
            "development": summarize(subset(path, development_years)),
            "holdout": summarize(subset(path, holdout_years)),
        }
        for key, path in paths.items()
    }
    years = {key: yearly_returns(path) for key, path in paths.items()}
    bench = config["comparators"]["primary_benchmark"]
    years_beating = sum(
        1 for year, value in years[primary["key"]].items() if value > years[bench].get(year, float("inf"))
    )

    # Core comparison on Core's own rebalance dates.
    core = load_core(config, calendar)
    core = core.loc[core.index >= calendar.min()]
    ai_periods = period_returns(paths[primary["key"]], list(core.index) + [calendar.max()])
    aligned = pd.concat([ai_periods.rename("ai"), core.rename("core")], axis=1).dropna()
    core_correlation = float(aligned["ai"].corr(aligned["core"]))
    periods_per_year = 252.0 / int(config["portfolio"]["rebalance_sessions"])
    core_sharpe = sharpe_ratio(aligned["core"], periods_per_year)
    half_mix_sharpe = sharpe_ratio(0.5 * aligned["ai"] + 0.5 * aligned["core"], periods_per_year)
    ai_sharpe_on_core_dates = sharpe_ratio(aligned["ai"], periods_per_year)

    boundaries = list(calendar[:: int(config["portfolio"]["rebalance_sessions"])]) + [calendar.max()]
    robust = config["robustness"]
    bootstrap = paired_bootstrap(
        period_returns(paths[primary["key"]], boundaries),
        period_returns(paths[bench], boundaries),
        iterations=int(robust["bootstrap_samples"]),
        block_length=int(robust["bootstrap_block_rebalances"]),
        seed=int(robust["bootstrap_seed"]),
        periods_per_year=periods_per_year,
    )

    stress_bps = float(config["acceptance_gates"]["beats_primary_benchmark_sharpe_at_stress_bps"])
    gates = evaluate_gates(
        gates=config["acceptance_gates"],
        strategy=summaries[primary["key"]],
        benchmark=summaries[bench],
        equal_weight=summaries["ai_universe_equal"],
        strategy_holdout=split[primary["key"]]["holdout"],
        benchmark_holdout=split[bench]["holdout"],
        strategy_stress=summarize(stress[stress_bps]),
        years_beating=years_beating,
        core_correlation=core_correlation,
        half_mix_sharpe=half_mix_sharpe,
        core_sharpe=core_sharpe,
    )
    passed = all(g["passed"] for g in gates)

    log = logs[primary["key"]]
    latest = log.iloc[-1]
    summary = {
        "schema_version": "1.0",
        "experiment": config["experiment"]["key"],
        "title": config["experiment"]["title"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "verdict": "passed_all_gates" if passed else "failed_gates",
        "promotion": "eligible" if passed else "experimental_only",
        "metrics": summaries,
        "development_holdout": split,
        "calendar_year_returns": years,
        "stress_costs": {str(bps): summarize(path) for bps, path in stress.items()},
        "core_comparison": {
            "periods": int(len(aligned)),
            "correlation": core_correlation,
            "core_sharpe": core_sharpe,
            "ai_sharpe_on_core_dates": ai_sharpe_on_core_dates,
            "half_mix_sharpe": half_mix_sharpe,
        },
        "bootstrap_vs_primary_benchmark": bootstrap,
        "gates": gates,
        "universe": {
            "tickers_with_sic_history": int(sic_history["ticker"].nunique()),
            "average_members": float(log["members"].mean()),
            "average_eligible": float(log["eligible"].mean()),
            "minimum_eligible": int(log["eligible"].min()),
        },
        "portfolio": {
            "rebalances": int(len(log)),
            "average_turnover": float(log["turnover"].mean()),
            "average_equity_exposure": float(paths[primary["key"]]["equity_exposure"].mean()),
            "latest_rebalance": str(pd.Timestamp(latest["date"]).date()),
            "latest_holdings": str(latest["holdings"]).split(","),
            "latest_bucket_weights": latest["bucket_weights"],
        },
        "limitations": [
            "The candidate list contains only securities listed when it was built; most stocks delisted before then are missing, which flatters a long-only test.",
            "Membership uses SEC SIC codes, which are coarse and rarely updated: bitcoin miners that became AI hosts stay outside the universe until their code changes, and SIC 4911/4931 includes all regulated utilities.",
            "SIC history is sampled for companies whose current code is in a bucket; a company that has since moved out of every bucket is missed.",
            "Observed after the run, not a rule change: SIC 7374 and 3690 also admit payments, software, fuel-cell and battery companies, and the strategy held several of them in 2021-2022.",
            "2021-2026 contains one AI boom. Passing shows the rule rode it, not that it will ride the next one.",
            "The model score comes from Salarium's broad point-in-time model, which predicts 5-day returns; Core uses the 20-day Liquid-500 model.",
        ],
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")

    combined = pd.DataFrame({"date": calendar.date})
    for key, path in paths.items():
        combined[key] = path["nav"].to_numpy()
    combined.to_csv(output / "daily_nav.csv", index=False, float_format="%.6f")
    log.drop(columns=["bucket_weights"]).to_csv(output / "rebalances.csv", index=False)
    write_website_artifact(summary, combined, config, ROOT / args.website_output)
    print(json.dumps({"verdict": summary["verdict"], "gates": gates}, indent=2, default=str))
    for key, metrics in summaries.items():
        print(f"{key:20s} ret {metrics['annualized_return']:.3f} vol {metrics['annualized_volatility']:.3f} "
              f"sharpe {metrics['sharpe']:.2f} mdd {metrics['max_drawdown']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
