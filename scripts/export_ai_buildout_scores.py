"""Export the AI-universe subset of Salarium's broad walk-forward scores.

The full score file (results/broad_walkforward/walkforward_oos_scores.csv,
~330 MB) is a local research artifact and is not tracked. This keeps only the
tickers that have SEC SIC history for the AI build-out study, so the
backtest can be reproduced from tracked files.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", default="results/broad_walkforward/walkforward_oos_scores.csv")
    parser.add_argument("--sic-history", default="data/ai_buildout/sic_history.csv")
    parser.add_argument("--output", default="data/ai_buildout/model_scores.csv.gz")
    args = parser.parse_args()

    tickers = set(pd.read_csv(ROOT / args.sic_history)["ticker"].astype(str))
    frames = []
    for chunk in pd.read_csv(
        ROOT / args.scores if not Path(args.scores).is_absolute() else args.scores,
        usecols=["date", "ticker", "score", "test_year", "model_configuration"],
        chunksize=500_000,
    ):
        frames.append(chunk.loc[chunk["ticker"].astype(str).isin(tickers)])
    scores = pd.concat(frames, ignore_index=True).sort_values(["date", "ticker"])
    if scores["model_configuration"].nunique() != 1:
        raise ValueError("Mixed model configurations in score file")
    scores.drop(columns=["model_configuration"]).to_csv(ROOT / args.output, index=False, float_format="%.8g")
    print(f"Exported {len(scores)} score rows for {scores['ticker'].nunique()} tickers, "
          f"{scores['date'].min()} to {scores['date'].max()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
