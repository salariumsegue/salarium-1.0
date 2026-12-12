"""Cross-sectional residual learners. No model here can modify Core."""
import numpy as np
import pandas as pd

FEATURES = ["reversal", "rsi14", "rsi_change", "short_trend", "acceleration",
            "downside", "tail", "range", "rsi_trend", "beta_reversal"]
CONTROLS = ["beta", "momentum", "trend", "vol"]
MODELS = ("expanding", "rolling", "online", "ensemble")


def cross_section(prices):
    """Input ends at decision close. The market proxy defines the session clock."""
    if len(prices) < 253 or not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("Invalid session window")
    p = prices.iloc[-253:].where(prices.iloc[-253:] > 0)
    r = p.pct_change(fill_method=None)
    market = r.SPY.tail(60)
    beta = r.tail(60).mul(market-market.mean(), axis=0).sum(min_count=60) / ((market-market.mean())**2).sum()

    def rsi(bars):
        delta = bars.diff().tail(14)
        return 100 * delta.clip(lower=0).sum(min_count=14) / delta.abs().sum(min_count=14).replace(0, np.nan)

    trend = p.iloc[-1]/p.iloc[-21]-1
    short = p.iloc[-1]/p.iloc[-6]-1
    vol = r.tail(20).std()
    strength = rsi(p)
    frame = pd.DataFrame(dict(
        beta=beta, momentum=p.iloc[-22]/p.iloc[0]-1, trend=trend, vol=vol,
        reversal=-r.iloc[-1], rsi14=strength, rsi_change=strength-rsi(p.iloc[:-5]),
        short_trend=short, acceleration=short-trend/4,
        downside=r.tail(20).clip(upper=0).std()/vol, tail=r.tail(20).max()/vol,
        range=p.iloc[-1]/p.tail(60).max()-1,
        rsi_trend=(strength-50)*trend, beta_reversal=-r.iloc[-1]*beta))
    return frame.drop(index=["SPY", "BIL"], errors="ignore").loc[
        lambda f: p[f.index].tail(61).notna().all()
    ].replace([np.inf,-np.inf], np.nan).dropna().sort_index()


def design(frame):
    ranks = (frame[CONTROLS + FEATURES].rank(pct=True)-.5).to_numpy()
    controls = np.column_stack([np.ones(len(frame)), ranks[:, :len(CONTROLS)]])
    x = ranks[:, len(CONTROLS):]
    return controls, x - controls @ np.linalg.lstsq(controls, x, rcond=None)[0]


def maturity(frame, returns):
    joined = frame.join(returns.rename("target"), how="inner").dropna()
    if len(joined) < .95*len(frame):
        raise ValueError("Less than 95% of labels observed")
    z, x = design(joined)
    y = joined.target.clip(-1, 1).to_numpy()
    residual = y - z @ np.linalg.lstsq(z, y, rcond=None)[0]
    return pd.Series(residual, index=joined.index), np.c_[x.T@x, x.T@residual]


def train(history, date, mode):
    if mode not in MODELS[:3]:
        raise ValueError("Unsupported learner")
    # Monthly learners see only labels already known before the first of the month.
    start = pd.Timestamp(date).replace(day=1)
    cutoff = pd.Timestamp(date) if mode == "online" else start
    total = np.zeros((len(FEATURES), len(FEATURES)+1))
    for available, matrix in history:
        t = pd.Timestamp(available)
        if t >= cutoff or (mode == "rolling" and t < start-pd.DateOffset(years=3)):
            continue
        weight = .5**((cutoff-t).days/90) if mode == "online" else 1.
        total += weight*np.asarray(matrix)
    if total.trace() <= 0:
        raise ValueError("No mature training data")
    penalty = total.trace()/len(FEATURES)*.1
    return np.linalg.solve(total[:, :-1]+np.eye(len(FEATURES))*penalty, total[:, -1])


def predict(frame, history, date):
    _, x = design(frame)
    coefficients = {m:train(history,date,m) for m in MODELS[:3]}
    scores = pd.DataFrame({m:x@w for m,w in coefficients.items()}, index=frame.index)
    scores["ensemble"] = scores.rank(pct=True).mean(axis=1)
    return scores, {k:v.tolist() for k,v in coefficients.items()}


def select(values, groups=None):
    # Cap correlated or known industry groups at 5 of 20 names.
    selected, counts = [], {}
    for ticker in values.dropna().sort_values(ascending=False, kind="stable").index:
        group = (groups or {}).get(ticker)
        if group and counts.get(group, 0) >= 5:
            continue
        selected.append(ticker)
        counts[group] = counts.get(group, 0)+1
        if len(selected) == 20:
            return {t: .05 for t in selected}
    raise ValueError("Insufficient breadth")
