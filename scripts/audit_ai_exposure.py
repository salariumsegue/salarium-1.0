"""Compare fixed and path-dependent allocations without changing the frozen research."""
from pathlib import Path
import json

import pandas as pd

from src.research.ai_buildout import simulate, summarize


def main():
    config = json.loads(Path("configs/ai_buildout_research.json").read_text())
    root = Path("data/ai_buildout")
    data = dict(prices=pd.read_csv(root / "prices.csv.gz"),
                sic_history=pd.read_csv(root / "sic_history.csv"),
                model_scores=pd.read_csv(root / "model_scores.csv.gz"))
    variant = next(v for v in config["comparators"]["variants"] if v["key"] == "ai_buildout")
    reference = None
    for label, baseline, enabled in [
        ("original", .75, True), ("fixed66", .66, False),
        ("fixed75", .75, False), ("fixed100", 1., False)
    ]:
        config["portfolio"]["baseline_equity_exposure"] = baseline
        config["portfolio"]["drawdown_controller"]["enabled"] = enabled
        daily, log = simulate(config=config, variant=variant, **data)
        basket = log[["date", "holdings"]]
        if reference is None:
            reference = basket
        pd.testing.assert_frame_equal(reference, basket)
        stats = summarize(daily)
        stats.update(mean_equity=float(daily.equity_exposure.mean()),
                     below_10pct=int((daily.equity_exposure < .10).sum()),
                     sessions=len(daily), rebalances=len(log))
        print("EXPOSURE", label, json.dumps(stats), flush=True)


if __name__ == "__main__":
    main()
