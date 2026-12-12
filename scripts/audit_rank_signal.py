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
    with open("results/continuous/signal_aware_covariance_results.csv") as f:
        for row in csv.DictReader(f):
            if (row["exposure_policy"] == "legacy_risk_scaled"
                    and row["risk_anchor"] == "shrinkage_max_diversification"
                    and float(row["signal_blend"]) in (0, .25)):
                paths[float(row["signal_blend"])][row["rebalance_date"]] = row
    dates = sorted(paths[0])
    assert dates == sorted(paths[.25]) and len(dates) == 137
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
    selections = []
    observations = []
    for date in sorted(scores):
        i = calendar.index(date)
        past = [prices[calendar[i-k]] for k in (0, 20, 21, 252)]
        rows = []
        names = []
        for ticker, (score, target, vol) in scores[date].items():
            if all(p.get(ticker, 0) > 0 for p in past):
                a, b, c, d = [p[ticker] for p in past]
                names.append(ticker)
                rows.append((score, target, c/d-1, a/b-1, vol))
        if len(rows) < 350:
            continue
        selections.append((date, dict(zip(names, rows))))
        x, y, *controls = [ranks(col) for col in zip(*rows)]
        raw = st.correlation(x, y)
        while controls:
            z = controls.pop()
            x, y = project(x, z), project(y, z)
            controls = [project(v, z) for v in controls]
        observations.append((date, len(x), raw, st.correlation(x, y)))
    # Enter one session after the score date. Equal weights and full equity
    # remove covariance sizing, score weighting and volatility management.
    streams = []
    for label, field in (("model", 0), ("12-1", 2), ("20d", 3)):
        held = {}
        returns = []
        for (start, rows), (end, _) in zip(selections, selections[1:]):
            a = calendar.index(start) + 1
            b = calendar.index(end) + 1
            assert b - a == 10
            order = sorted(rows, key=lambda t: (-rows[t][field], t))
            keep = [t for t in order[:15] if t in held]
            basket = (keep + [t for t in order if t not in keep])[:10]
            # Missing entry quote: leave that slot in cash. Never infer an exit.
            missing = [t for t in basket if not prices[calendar[a]].get(t, 0) > 0]
            if missing:
                print("Unfilled", calendar[a], label, missing)
                if set(missing) & held.keys():
                    raise ValueError("Missing mark for existing holding")
                basket = [t for t in basket if t not in missing]
            turnover = sum(abs((.1 if t in basket else 0) - held.get(t, 0))
                           for t in set(basket) | set(held))
            gross = {t: .1 * prices[calendar[b]][t] / prices[calendar[a]][t] for t in basket}
            total = sum(gross.values()) + .1 * len(missing)
            returns.append((1-.001*turnover)*total-1)
            held = {t: v/total for t, v in gross.items()}
        streams.append(returns)
        sessions = calendar.index(selections[-1][0]) - calendar.index(selections[0][0])
        print(label, len(returns), sessions, "CAGR",
              math.prod(1+r for r in returns)**(252/sessions)-1)
    for comparison in streams[1:]:
        print("model minus momentum", estimate([a-b for a,b in zip(streams[0], comparison)]))
    print(observations[0], observations[-1], len(observations))
    for start in ("2021", "2024"):
        subset = [row for row in observations if row[0] >= start]
        print(start, len(subset), "raw and partial rank IC, HAC 95% intervals",
              [estimate([r[k] for r in subset]) for k in (2, 3)])


if __name__ == "__main__":
    main()
