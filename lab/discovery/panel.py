"""Point-in-time monthly research panel.

Every value in a row dated d was public before d: a filing counts from the day
after its SEC filing date (plus an optional extra delay for stress tests), and
each fiscal period keeps the value from its first filing, so later restatements
and prior-year comparatives cannot leak back. Membership is the S&P 500 list in
force on d, not today's list.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

FIELDS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    "rnd": ["ResearchAndDevelopmentExpense"],
    "buybacks": ["PaymentsForRepurchaseOfCommonStock"],
    "dividends": ["PaymentsOfDividends"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "equity": ["StockholdersEquity"],
    "current_assets": ["AssetsCurrent"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue"],
    "shares": ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding"],
}
FLOWS = {"revenue", "gross_profit", "operating_income", "net_income", "cfo", "capex", "rnd",
         "buybacks", "dividends"}
STOCKS = set(FIELDS) - FLOWS - {"shares"}
MAX_AGE_DAYS = 456          # a fiscal year older than 15 months is stale
QUARTER_MAX_AGE_DAYS = 200


@dataclass
class Inputs:
    prices: pd.DataFrame       # adjusted close, dates x tickers
    closes: pd.DataFrame       # split-adjusted close (not dividend adjusted)
    volume: pd.DataFrame
    split_after: pd.DataFrame  # cumulative split ratio after each date, dates x tickers
    facts: pd.DataFrame        # ticker, field, kind, end, filed, val
    membership: pd.DataFrame   # ticker, start, end
    cik: pd.DataFrame          # ticker, cik, method, removed flag
    insider: pd.DataFrame | None = None   # Form 4 open-market trades
    text: pd.DataFrame | None = None      # 10-K language change
    insider_quarters: frozenset | None = None  # proof of archive completeness for discovery


def _tag_priority():
    return {tag: (field, rank) for field, tags in FIELDS.items() for rank, tag in enumerate(tags)}


def normalize_facts(raw: pd.DataFrame, cik_map: pd.DataFrame) -> pd.DataFrame:
    """Raw SEC rows -> one first-reported value per ticker, field, period kind and end."""
    prio = _tag_priority()
    raw = raw[raw.tag.isin(prio)].copy()
    raw["field"] = raw.tag.map(lambda t: prio[t][0])
    raw["rank"] = raw.tag.map(lambda t: prio[t][1])
    raw = raw[(raw.unit == "USD") | ((raw.field == "shares") & (raw.unit == "shares"))]
    for col in ("start", "end", "filed"):
        raw[col] = pd.to_datetime(raw[col], errors="coerce")
    raw = raw.dropna(subset=["end", "filed", "val"])
    raw = raw[raw.filed >= raw.end]
    days = (raw.end - raw.start).dt.days
    raw["kind"] = np.select(
        [raw.field.isin(FLOWS) & days.between(350, 380),
         raw.field.isin(FLOWS) & days.between(80, 100),
         raw.field.isin(FLOWS) & days.between(260, 290),
         ~raw.field.isin(FLOWS)],
        ["annual", "quarter", "ytd9", "instant"], default="")
    raw = raw[raw.kind != ""]
    # Keep the first filing of each period. Ties on filing date go to the preferred tag.
    raw = raw.sort_values(["cik", "field", "kind", "end", "filed", "rank"])
    first = raw.drop_duplicates(["cik", "field", "kind", "end"], keep="first")
    mapping = cik_map.dropna(subset=["cik"])
    mapping = mapping[mapping.cik.astype(str) != ""].copy()
    mapping["cik"] = mapping.cik.astype(int)
    out = first.merge(mapping[["ticker", "cik"]], on="cik")
    return out[["ticker", "field", "kind", "start", "end", "filed", "val"]].reset_index(drop=True)


def derive_fourth_quarters(facts: pd.DataFrame) -> pd.DataFrame:
    """Q4 = fiscal year minus nine-month year-to-date, known when the 10-K is filed."""
    fy = facts[facts.kind == "annual"]
    ytd = facts[facts.kind == "ytd9"]
    if fy.empty or ytd.empty:
        return facts
    m = fy.merge(ytd, on=["ticker", "field", "start"], suffixes=("", "_9m"))
    m = m[(m.end - m.end_9m).dt.days.between(80, 100)]
    q4 = m.assign(kind="quarter", start=m.end_9m + pd.Timedelta(days=1), val=m.val - m.val_9m,
                  filed=m[["filed", "filed_9m"]].max(axis=1))[facts.columns]
    have = facts[facts.kind == "quarter"][["ticker", "field", "end"]]
    q4 = q4.merge(have, how="left", indicator=True, on=["ticker", "field", "end"])
    q4 = q4[q4._merge == "left_only"].drop(columns="_merge")
    return pd.concat([facts[facts.kind != "ytd9"], q4], ignore_index=True)


def rebalance_dates(index: pd.DatetimeIndex, start: str, end: str | None = None) -> list[pd.Timestamp]:
    s = pd.Series(index, index=index)
    s = s[(s >= pd.Timestamp(start)) & ((s <= pd.Timestamp(end)) if end else True)]
    return list(s.groupby([s.index.year, s.index.month]).max())


def members_on(membership: pd.DataFrame, day: pd.Timestamp) -> set[str]:
    start = pd.to_datetime(membership.start)
    stop = pd.to_datetime(membership.end.replace("", None), errors="coerce")
    live = (start <= day) & (stop.isna() | (stop > day))
    return set(membership.ticker[live])


def _asof(table: pd.DataFrame, keys: pd.DataFrame, lag_days: int, max_age: int, prefix: str) -> pd.DataFrame:
    """Latest period first reported before each (ticker, date), and the same period a year earlier.

    The current period is the one with the latest fiscal end among periods already
    public, so a late filing for an older period cannot displace a newer one.
    """
    if table.empty:
        return pd.DataFrame(index=keys.index)
    left = keys.reset_index().sort_values("date")
    out = {}
    for field, part in table.groupby("field"):
        part = part.drop_duplicates(["ticker", "end"]).copy()
        part["known"] = part.filed + pd.Timedelta(days=1 + lag_days)
        part = part.sort_values(["ticker", "known"])
        part["max_end"] = part.groupby("ticker").end.cummax()
        hit = pd.merge_asof(left, part.sort_values("known")[["ticker", "known", "max_end"]],
                            left_on="date", right_on="known", by="ticker", direction="backward")
        hit = hit.drop(columns="known").merge(part[["ticker", "end", "val"]], how="left",
                                              left_on=["ticker", "max_end"], right_on=["ticker", "end"])
        hit = hit.set_index("index").reindex(keys.index)
        fresh = (hit.date - hit.end).dt.days <= max_age
        out[f"{prefix}{field}"] = hit.val.where(fresh)
        prior = hit.loc[fresh, ["ticker", "date", "end"]].copy()
        prior["target"] = prior.end - pd.Timedelta(days=365)
        prior = prior.reset_index().sort_values("target")
        pe = part.rename(columns={"end": "pend", "val": "pval"}).sort_values("pend")
        pm = pd.merge_asof(prior, pe[["ticker", "pend", "pval", "known"]], left_on="target",
                           right_on="pend", by="ticker", direction="nearest",
                           tolerance=pd.Timedelta(days=40))
        pm = pm[pm.known <= pm.date].set_index("index")
        out[f"{prefix}prev_{field}"] = pm.pval.reindex(keys.index)
    return pd.DataFrame(out, index=keys.index)


def _quarter_features(facts: pd.DataFrame, keys: pd.DataFrame, lag_days: int) -> pd.DataFrame:
    """Latest single quarter, same quarter a year earlier, and the quarter before each of them."""
    q = facts[facts.kind == "quarter"]
    out = {}
    for field in ("net_income", "operating_income", "revenue"):
        part = q[q.field == field].copy()
        if part.empty:
            continue
        part["known"] = part.filed + pd.Timedelta(days=1 + lag_days)
        part = part.sort_values(["ticker", "end"])
        g = part.groupby("ticker")
        series = {}
        for k, name in ((0, "q0"), (1, "q1"), (4, "q4"), (5, "q5")):
            series[name] = g.val.shift(k)
            series[name + "_end"] = g.end.shift(k)
            series[name + "_known"] = g.known.shift(k)
        for name, s in series.items():
            part[name] = s
        part = part.sort_values("known")
        left = keys.reset_index().sort_values("date")
        hit = pd.merge_asof(left, part[["ticker", "known", "end", "q0", "q1", "q4", "q5",
                                        "q1_end", "q4_end", "q5_end", "q1_known", "q4_known", "q5_known"]],
                            left_on="date", right_on="known", by="ticker", direction="backward")
        hit = hit.set_index("index")
        ok = (hit.date - hit.end).dt.days <= QUARTER_MAX_AGE_DAYS
        for col in ("q1_known", "q4_known", "q5_known"):
            ok &= hit[col] <= hit.date
        ok &= (hit.end - hit.q4_end).dt.days.between(350, 380)
        ok &= (hit.end - hit.q1_end).dt.days.between(80, 100)
        ok &= (hit.q1_end - hit.q5_end).dt.days.between(350, 380)
        for name in ("q0", "q1", "q4", "q5"):
            out[f"{field}_{name}"] = hit[name].where(ok)
    return pd.DataFrame(out, index=keys.index)


def _shares(facts: pd.DataFrame, keys: pd.DataFrame, split_after: pd.DataFrame, lag_days: int) -> pd.Series:
    """Latest reported share count, restated to today's split basis."""
    s = facts[(facts.field == "shares")].copy()
    if s.empty:
        return pd.Series(np.nan, index=keys.index)
    s["known"] = s.filed + pd.Timedelta(days=1 + lag_days)
    s = s.sort_values(["known", "end"]).drop_duplicates(["ticker", "known"], keep="last")
    left = keys.reset_index().sort_values("date")
    hit = pd.merge_asof(left, s[["ticker", "known", "end", "val"]], left_on="date", right_on="known",
                        by="ticker", direction="backward").set_index("index")
    hit = hit[(hit.date - hit.end).dt.days <= 200]
    # Share counts are as of `end`; adjusted closes are on today's split basis.
    events = split_events(split_after)
    factor = pd.Series(1.0, index=hit.index)
    if not events.empty:
        m = hit.reset_index()[["index", "ticker", "end"]].merge(events, on="ticker")
        m = m[m.date > m.end]
        factor = factor.mul(m.groupby("index").ratio.prod(), fill_value=1.0).reindex(hit.index)
    return (hit.val * factor).reindex(keys.index)


def split_events(split_after: pd.DataFrame) -> pd.DataFrame:
    """Recover (ticker, date, ratio) events from the cumulative factor table."""
    rows = []
    for t in split_after.columns:
        col = split_after[t]
        if (col == 1.0).all():
            continue
        step = col / col.shift(-1)
        for d, r in step[(step - 1).abs() > 1e-9].dropna().items():
            nxt = split_after.index[split_after.index.get_loc(d) + 1]
            rows.append((t, nxt, float(r)))
    return pd.DataFrame(rows, columns=["ticker", "date", "ratio"])


def price_features(inp: Inputs, dates: list[pd.Timestamp], *, labels=True) -> dict[pd.Timestamp, pd.DataFrame]:
    px = inp.prices
    rets = px.pct_change(fill_method=None)
    spy = rets.get("SPY")
    out = {}
    pos = {d: px.index.get_loc(d) for d in dates}
    for d in dates:
        i = pos[d]
        if i < 260:
            continue
        window = rets.iloc[i - 251:i + 1]
        vol = rets.iloc[i - 59:i + 1].std() * np.sqrt(252)
        mom = px.iloc[i - 21] / px.iloc[i - 252] - 1
        rev = px.iloc[i] / px.iloc[i - 21] - 1
        beta = np.nan
        if spy is not None:
            m = window["SPY"]
            cov = window.sub(window.mean()).mul(m - m.mean(), axis=0).mean()
            beta = cov / m.var(ddof=0)
        dollar = (inp.closes.iloc[i - 62:i + 1] * inp.volume.iloc[i - 62:i + 1]).median()
        # Do not invent liquidation proceeds when the exit quote is missing.
        j0, j1 = i + 1, min(i + 22, len(px) - 1)
        if not labels or j0 >= len(px) or j1 - j0 < 21:
            fwd = pd.Series(np.nan, index=px.columns)
        else:
            start = px.iloc[j0]
            end = px.iloc[j1]
            fwd = end / start - 1
        out[d] = pd.DataFrame(dict(price=inp.closes.iloc[i], mom12_1=mom, rev1m=rev, vol60=vol,
                                   beta=beta, dollar_volume=dollar, fwd=fwd,
                                   exit_date=px.index[i+22] if i+22<len(px) else pd.NaT))
    return out


def build_panel(inp: Inputs, start: str, end: str | None = None, lag_days: int = 0,
                universe: str = "pit", *, labels=True) -> pd.DataFrame:
    """One row per (date, ticker). universe='pit' uses members on each date; 'survivor'
    uses the last membership snapshot on every date, which reproduces survivorship bias."""
    dates = rebalance_dates(inp.prices.index, start, end)
    pf = price_features(inp, dates, labels=labels)
    last = pd.to_datetime(inp.membership.start).max()
    survivors = members_on(inp.membership, last)
    rows = []
    for d in pf:
        names = members_on(inp.membership, d) if universe == "pit" else survivors
        names = sorted(n for n in names if n in pf[d].index)
        frame = pf[d].loc[names].copy()
        frame["member_count"] = len(members_on(inp.membership, d))
        frame.index.name = "ticker"
        frame["date"] = d
        rows.append(frame.reset_index())
    panel = pd.concat(rows, ignore_index=True)
    panel = panel[panel.price.notna()].reset_index(drop=True)
    keys = panel[["ticker", "date"]]
    facts = derive_fourth_quarters(inp.facts)
    annual = facts[(facts.kind == "annual") & facts.field.isin(FLOWS)]
    # Balance sheet items reported on the fiscal year end date (10-K instants).
    inst = facts[(facts.kind == "instant") & facts.field.isin(STOCKS)]
    fy_ends = annual[["ticker", "end"]].drop_duplicates()
    inst_fy = inst.merge(fy_ends, on=["ticker", "end"])
    parts = [panel,
             _asof(annual, keys, lag_days, MAX_AGE_DAYS, ""),
             _asof(inst_fy, keys, lag_days, MAX_AGE_DAYS, ""),
             _quarter_features(facts, keys, lag_days)]
    panel = pd.concat(parts, axis=1)
    if inp.insider is not None:
        from lab.discovery.altdata import insider_features
        panel = pd.concat([panel, insider_features(inp.insider, keys, lag_days, inp.insider_quarters)], axis=1)
    if inp.text is not None:
        from lab.discovery.altdata import text_features
        panel = pd.concat([panel, text_features(inp.text, keys, lag_days)], axis=1)
    panel["shares"] = _shares(facts, keys, inp.split_after, lag_days)
    panel["market_cap"] = panel.price * panel.shares
    panel.loc[panel.market_cap <= 0, "market_cap"] = np.nan
    return panel


def load_inputs(folder: Path, membership: Path, alt: Path | None = None) -> Inputs:
    prices = pd.read_csv(folder / "prices.csv.gz", parse_dates=["date"])
    prices = prices.drop_duplicates(["date", "ticker"])
    wide = {c: prices.pivot(index="date", columns="ticker", values=c).sort_index()
            for c in ("adj_close", "close", "volume")}
    splits_path = folder / "splits.csv"
    idx, cols = wide["close"].index, wide["close"].columns
    split_after = pd.DataFrame(1.0, index=idx, columns=cols)
    if splits_path.exists():
        sp = pd.read_csv(splits_path, parse_dates=["date"])
        for t, g in sp.groupby("ticker"):
            if t not in split_after:
                continue
            factor = pd.Series(1.0, index=idx)
            for _, r in g.iterrows():
                factor[idx < r.date] *= r.ratio
            split_after[t] = factor.values
    cik = pd.read_csv(folder / "cik_map.csv", dtype={"cik": "string"}, keep_default_na=False)
    members = pd.read_csv(membership, keep_default_na=False)
    removed = set(members.ticker) - members_on(members, pd.to_datetime(members.start).max())
    cik["removed"] = cik.ticker.isin(removed)
    raw = pd.read_csv(folder / "sec_facts.csv.gz", dtype={"fp": "string", "fy": "string"})
    facts = normalize_facts(raw, cik.replace({"cik": {"": None}}))
    insider = text = None
    if alt is not None and alt.exists():
        from lab.discovery.altdata import load_insider, load_text
        insider = load_insider(alt / "insider.csv.gz", cik)
        text = load_text(alt, cik)
    return Inputs(prices=wide["adj_close"], closes=wide["close"], volume=wide["volume"],
                  split_after=split_after, facts=facts, membership=members, cik=cik,
                  insider=insider, text=text)


def restore_discovery_history(inp: Inputs) -> dict:
    """Apply the reviewed phase-3 issuer links solely to discovery-era observations.

    Keep the raw loader shared with other studies unchanged. Never infer a CIK for
    an entire ticker history, propagate a current SIC, or fabricate an exit quote.
    """
    from phase3.recovery import repair

    cutoff = pd.Timestamp("2020-01-01")
    dev = inp.prices.index[inp.prices.index < cutoff]
    if dev.empty:
        return {}
    # The reviewer may only inspect development observations, including for
    # recycled symbols. Its CIK checks and partial-history floors remain binding.
    def dated(frame):
        return None if frame is None else frame.loc[frame.filed < cutoff].copy()

    columns = ("prices", "closes", "volume", "split_after")
    subset = Inputs(**{key: getattr(inp, key).loc[dev].copy() for key in columns},
                    membership=inp.membership.copy(), cik=inp.cik,
                    facts=dated(inp.facts), insider=dated(inp.insider), text=dated(inp.text))
    audit = repair(subset)
    restored = audit["symbols"]
    if not restored:
        return audit
    for key in columns:
        target = getattr(inp, key)
        for symbol in restored:
            target.loc[dev, symbol] = getattr(subset, key)[symbol]
            if key == "split_after":
                # Closes are on today's split basis. Retain mechanical split
                # factors after the cutoff, never prices, volume or labels.
                source = audit["details"][symbol]["source"]
                later = target.index >= cutoff
                target.loc[later, symbol] = target.loc[later, source]
    for key in ("facts", "insider", "text"):
        full = getattr(inp, key)
        if full is None:
            continue
        recovered = getattr(subset, key)
        additions = recovered[recovered.ticker.isin(restored) & ~recovered.ticker.isin(
            full.loc[full.filed < cutoff, "ticker"])]
        if not additions.empty:
            setattr(inp, key, pd.concat([full, additions], ignore_index=True))
    # Apply only paired development-era corrections (e.g. HRS to LHX).
    for col in ("start", "end"):
        revised = subset.membership[col]
        changed = revised.ne(inp.membership[col]) & revised.lt("2020-01-01")
        inp.membership.loc[changed, col] = revised[changed]
    return audit


def load_discovery_inputs(folder: Path, membership: Path, alt: Path | None = None) -> Inputs:
    inp = load_inputs(folder, membership, alt)
    audit = restore_discovery_history(inp)
    if inp.insider is not None:
        from lab.discovery.altdata import filing_quarters
        inp.insider_quarters = filing_quarters(alt)
    print("Development issuer aliases", audit.get("details", {}))
    return inp
