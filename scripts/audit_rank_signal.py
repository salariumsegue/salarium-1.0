"""Exploratory cross-sectional attribution. Run from the research repository root."""
import csv
import math
import statistics as st
from collections import defaultdict


def ranks(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[i]] == values[order[j]]:
            j += 1
        for k in order[i:j]:
            result[k] = (i + j - len(values)) / 2
        i = j
    return result


def project(x, z):
    scale = sum(a*b for a, b in zip(x, z)) / sum(b*b for b in z)
    return [a-scale*b for a, b in zip(x, z)]


def estimate(samples):
    mean = st.mean(samples)
    errors = [x-mean for x in samples]
    variance = sum(x*x for x in errors)
    for lag in range(1, 5):
        variance += 2*(1-lag/5)*sum(x*y for x, y in zip(errors, errors[lag:]))
    se = math.sqrt(variance)/len(samples)
    return tuple(round(x, 5) for x in (mean, mean-1.96*se, mean+1.96*se))


def main():
    paths = defaultdict(dict)
    with open("results/signal_aware_covariance/signal_aware_covariance_results.csv") as f:
        for row in csv.DictReader(f):
            if (row["exposure_policy"] == "legacy_risk_scaled"
                    and row["risk_anchor"] == "shrinkage_max_diversification"
                    and float(row["signal_blend"]) in (0, .25)):
                paths[float(row["signal_blend"])][row["rebalance_date"]] = row
    dates = sorted(paths[0])
    assert dates == sorted(paths[.25]) and len(dates) == 139
    print("Identical baskets", sum(set(paths[0][d]["holdings"].split(",")) ==
                                    set(paths[.25][d]["holdings"].split(",")) for d in dates))
    print("10d weight increment", estimate([float(paths[.25][d]["net_return"]) -
                                             float(paths[0][d]["net_return"]) for d in dates]))
    prices = defaultdict(dict)
    with open("data/processed/training_data_liquid500_model_safe_with_global_macro.csv") as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            if row[0] >= "2019-01-01" and row[7]:
                prices[row[0]][row[1]] = float(row[7])
    calendar = sorted(prices)
    scores = defaultdict(dict)
    with open("results/horizon_walkforward/horizon_20d/walkforward_oos_scores.csv") as f:
        for row in csv.DictReader(f):
            if row["date"] in paths[0]:
                scores[row["date"]][row["ticker"]] = tuple(float(row[k]) for k in
                    ("score", "target_return", "volatility_20d"))
    observations = []
    for date in sorted(scores):
        i = calendar.index(date)
        past = [prices[calendar[i-k]] for k in (0, 20, 21, 252)]
        rows = []
        for ticker, (score, target, vol) in scores[date].items():
            if all(p.get(ticker, 0) > 0 for p in past):
                a, b, c, d = [p[ticker] for p in past]
                rows.append((score, target, c/d-1, a/b-1, vol))
        if len(rows) < 350:
            continue
        x, y, *controls = [ranks(col) for col in zip(*rows)]
        raw = st.correlation(x, y)
        while controls:
            z = controls.pop()
            x, y = project(x, z), project(y, z)
            controls = [project(v, z) for v in controls]
        observations.append((date, len(x), raw, st.correlation(x, y)))
    print(observations[0], observations[-1], len(observations))
    for start in ("2021", "2024"):
        subset = [row for row in observations if row[0] >= start]
        print(start, len(subset), "raw and partial rank IC, HAC 95% intervals",
              [estimate([r[k] for r in subset]) for k in (2, 3)])


if __name__ == "__main__":
    main()
