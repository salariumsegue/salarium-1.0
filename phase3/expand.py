"""Research-only SEC coverage extensions. No remote reads or zero imputation."""
import numpy as np
import pandas as pd
from lab.discovery.panel import FLOWS, STOCKS, MAX_AGE_DAYS

KEY = ["ticker", "field", "end"]
FY = ["ticker", "end"]


def _join_periods(left, quarters):
    # Require exactly adjacent inclusive dates; no interpolation across missing quarters.
    lhs = left.assign(next_start=left.end + pd.Timedelta(days=1)).drop(columns="end")
    rhs = quarters.rename(columns={"start": "next_start", "val": "amount", "filed": "release"})
    out = lhs.merge(rhs, on=["ticker", "field", "next_start"])
    out["filed"] = out[["filed", "release"]].max(axis=1)
    out["val"] = out.val + out.amount
    return out[left.columns]


def expand(inp):
    """Mutate development facts. First public value wins; direct reports win ties.

    Fiscal year boundaries must be observable from a published annual flow.
    Also gate annual balance-sheet use on the first release proving that boundary.
    This adapter is for the annual research panel only.
    """
    facts = inp.facts.loc[inp.facts.filed < pd.Timestamp("2020-01-01")].copy()
    annual = facts.loc[facts.kind.eq("annual") & facts.field.isin(FLOWS)]
    proof = annual.groupby(FY, as_index=False).filed.min().rename(columns={"filed": "anchor"})
    facts = facts.merge(proof, on=FY, how="left")
    delay = facts.kind.eq("instant") & facts.field.isin(STOCKS) & (facts.filed < facts.anchor)
    facts.loc[delay, "filed"] = facts.loc[delay, "anchor"]
    facts = facts.drop(columns="anchor")

    flows = facts.loc[facts.field.isin(FLOWS) & np.isfinite(facts.val)
                      & (facts.end <= facts.filed), KEY + ["start", "filed", "val", "kind"]]
    duration = (flows.end - flows.start).dt.days
    q = flows.loc[flows.kind.eq("quarter") & duration.between(80, 100)].drop(columns="kind")
    nine = flows.loc[flows.kind.eq("ytd9") & duration.between(260, 290)].drop(columns="kind")
    four = q
    for _ in range(3):
        four = _join_periods(four, q)
    candidates = pd.concat([_join_periods(nine, q).assign(method="nine_plus_one"),
                            four.assign(method="four_quarters")], ignore_index=True)
    # Match fiscal start as well as end, avoiding rolling windows and stub years.
    anchors = annual.groupby(FY + ["start"], as_index=False).filed.min().rename(columns={"filed":"anchor"})
    candidates = candidates.merge(anchors, on=FY + ["start"])
    candidates["filed"] = candidates[["filed", "anchor"]].max(axis=1)
    candidates = candidates[(candidates.end - candidates.start).dt.days.between(350, 380)]
    candidates = candidates[np.isfinite(candidates.val)].sort_values("filed", kind="stable")
    candidates = candidates.drop_duplicates(KEY).merge(
        annual[KEY + ["filed"]].rename(columns={"filed": "direct"}), on=KEY, how="left")
    extra = candidates[candidates.direct.isna() | (candidates.filed < candidates.direct)].copy()
    extra["kind"] = "annual"
    if not extra.empty:
        facts = pd.concat([facts, extra[facts.columns]], ignore_index=True)
        facts = facts.sort_values("filed", kind="stable").drop_duplicates(KEY + ["kind"])
    inp.facts = facts.reset_index(drop=True)
    return dict(added=int(extra.direct.isna().sum()), earlier=int(extra.direct.notna().sum()),
                delayed_instants=int(delay.sum()), four_quarters=int((extra.method=="four_quarters").sum()),
                nine_plus_one=int((extra.method=="nine_plus_one").sum()))


def apply_proxy(p, inp):
    """Optional sensitivity only. Assets minus parent equity includes minority claims.

    Require aligned annual periods and first-public values. Never change SEC source
    facts. Apply to a separate panel copy when comparing with strict coverage.
    """
    facts = inp.facts
    fy = facts.loc[facts.kind.eq("annual") & facts.field.isin(FLOWS), FY].drop_duplicates()
    inst = facts[facts.kind.eq("instant") & facts.field.isin(["assets", "equity"])].merge(fy, on=FY)
    p["proxy_used"] = False
    if inst.empty or "equity" not in p:
        return 0
    wide = inst.pivot(index=FY, columns="field", values="val")
    if "equity" not in wide or "assets" not in wide:
        return 0
    complete = wide.dropna()
    if complete.empty:
        return 0
    pair = complete.copy()
    pair["known"] = inst.groupby(FY).filed.max() + pd.Timedelta(days=1)
    pair = pair.reset_index().sort_values(["known", "end"])
    pair = pair[pair.end.eq(pair.groupby("ticker").end.cummax())]
    keys = p[["ticker", "date"]].assign(row_id=np.arange(len(p))).sort_values("date")
    aligned = pd.merge_asof(keys, pair, left_on="date", right_on="known", by="ticker")
    aligned = aligned.sort_values("row_id").set_axis(p.index)
    proxy = aligned.assets - aligned.equity
    ok = (p.liabilities.isna() & p.assets.eq(aligned.assets) & p.equity.eq(aligned.equity)
          & (aligned.date - aligned.end).dt.days.between(0, MAX_AGE_DAYS)
          & np.isfinite(proxy) & proxy.ge(0) & p.assets.gt(0))
    p.loc[ok, "liabilities"] = proxy[ok]
    p["proxy_used"] = ok
    return int(ok.sum())
