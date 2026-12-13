"""Restore issuer history under retired tickers without rewriting the source panel.

Each change needs a reviewed corporate notice, the same SEC issuer on the
current quote series, and adjacent index spells. No mergers, bankruptcies,
ticker resemblance or interpolated/delisting proceeds. Alias columns retain
lookback/exit dates outside membership. Eligibility still uses members_on.
"""
import numpy as np
import pandas as pd

# old: next symbol, effective boundary, current quote symbol, CIK, source.
RENAMES = {
    "ANTM": ("ELV","2022-06-28","ELV",1156039,"https://ir.elevancehealth.com/resources/faqs-corporate-actions/default.aspx"),
    "WLTW": ("WTW","2022-01-10","WTW",1140536,"https://investors.wtwco.com/news-releases/news-release-details/willis-towers-watson-announces-nasdaq-ticker-symbol-change-wltw"),
    "BLL": ("BALL","2022-05-10","BALL",9389,"https://www.ball.com/our-company/ball-stories/ticker-symbol-changed-to-ball"),
    "ABC": ("COR","2023-08-30","COR",1140859,"https://www.cencora.com/newsroom/amerisourcebergen-becomes-cencora"),
    "PKI": ("RVTY","2023-05-16","RVTY",31791,"https://infomemo.theocc.com/infomemos?number=52414"),
    "RE": ("EG","2023-07-10","EG",1095073,"https://infomemo.theocc.com/infomemos?number=52726"),
    "MMC": ("MRSH","2026-01-14","MRSH",62709,"https://www.marsh.com/en/corp/about/news/marsh-mclennan-to-change-nyse-symbol-to-mrsh.html"),
    "BK": ("BNY","2026-05-21","BNY",1390777,"https://www.bny.com/corporate/global/en/about-us/newsroom/press-release/bny-announces-planned-change-of-stock-ticker-symbol-to-bny-130465.html"),
    "NLOK": ("GEN","2022-11-08","GEN",849399,"https://infomemo.theocc.com/infomemos?number=51308"),
    "SYMC": ("NLOK","2019-11-05","GEN",849399,"https://www.sec.gov/Archives/edgar/data/849399/000110465919059239/tm1921662d1_ex99-01.htm"),
}


def repair(inp):
    """Mutate a phase-3-only Inputs copy, pre-truncated to development dates."""
    idx = inp.prices.index
    if not len(idx) or idx.max() >= pd.Timestamp("2020-01-01"):
        raise ValueError("Expected only pre-2020 development quotes")
    members = inp.membership.copy()
    members["start"] = pd.to_datetime(members.start)
    members["end"] = pd.to_datetime(members.end.replace("", None))
    first = max(idx.min(), pd.Timestamp("2010-01-01"))
    masks = {}
    for r in members.itertuples():
        mask = (idx >= max(r.start, first)) & ((idx < r.end) if pd.notna(r.end) else True)
        if mask.any():
            masks[r.ticker] = masks.get(r.ticker, False) | mask

    def observed(t, mask):
        if t not in inp.prices:
            return 0
        s = inp.prices.loc[mask, t]
        return int((np.isfinite(s) & (s > 0)).sum())

    missing = sorted(t for t,m in masks.items() if not observed(t,m))
    candidates = sorted(set(missing) & RENAMES.keys())
    restored, withheld = {}, {}
    for old in candidates:
        _, _, source, cik, _ = RENAMES[old]
        cur = old
        while cur != source:
            nxt, boundary, _, _, _ = RENAMES[cur]
            d = pd.Timestamp(boundary)
            spell = members.loc[members.ticker.eq(cur)]
            if len(spell)!=1 or spell.end.iloc[0]!=d or not (
                (members.ticker==nxt) & (members.start==d)).any():
                break
            cur = nxt
        ids = pd.to_numeric(inp.cik.loc[inp.cik.ticker==source,"cik"], errors="coerce")
        prior = pd.to_numeric(inp.cik.loc[inp.cik.ticker==old,"cik"], errors="coerce").dropna()
        frames = [inp.prices, inp.closes, inp.volume, inp.split_after]
        count = observed(source, masks[old])
        if cur != source:
            withheld[old] = "unverified membership transition"
        elif len(ids)!=1 or pd.isna(ids.iloc[0]) or ids.iloc[0]!=cik or (prior!=cik).any():
            withheld[old] = "issuer mismatch"
        elif any(source not in f or old in f or not idx.equals(f.index) for f in frames):
            withheld[old] = "missing source or existing symbol"
        elif not count:
            withheld[old] = "no in-spell quotes"
        else:
            for frame in frames:
                frame[old] = frame[source].copy()
            # Only copy the reviewed issuer. Existing observations take priority.
            for key in ("facts", "insider", "text"):
                data = getattr(inp,key,None)
                if data is not None and "ticker" in data and not (data.ticker==old).any():
                    extra = data.loc[data.ticker.eq(source)].assign(ticker=old)
                    if not extra.empty:
                        setattr(inp,key,pd.concat([data,extra],ignore_index=True))
            restored[old] = dict(source=source,cik=cik,observations=count)
    return dict(recovered=len(restored), candidates=len(candidates), symbols=sorted(restored),
                missing=len(missing)-len(restored), before=len(missing), details=restored,
                withheld=withheld, unresolved=sorted(set(missing)-restored.keys()),
                through=str(idx.max().date()), verified_delisting_returns=False)
