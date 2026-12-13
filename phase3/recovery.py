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
    "FB": ("META","2022-06-09","META",1326801,"https://investor.atmeta.com/investor-news/press-release-details/2022/Meta-Platforms-Inc.-to-Change-Ticker-Symbol-to-META-on-June-9/default.aspx"),
    "FLT": ("CPAY","2024-03-25","CPAY",1175454,"https://investor.corpay.com/news-releases/news-release-details/fleetcor-announces-rebranding-corpay-0/"),
    "JEC": ("J","2019-12-10","J",52988,"https://invest.jacobs.com/news/investor-news/news-details/2019/Jacobs-Announces-New-NYSE-Stock-Ticker-Symbol-Launching-New-Global-Brand-That-Reflects-Transformation-11-24-2019/default.aspx"),
    "CTL": ("LUMN","2020-09-18","LUMN",18926,"https://www.sec.gov/Archives/edgar/data/18926/000119312520304586/d71866d8k.htm"),
    "TMK": ("GL","2019-08-09","GL",320335,"https://infomemo.theocc.com/infomemos?number=45473"),
    "BHGE": ("BKR","2019-10-18","BKR",1701605,"https://investors.bakerhughes.com/news/press-releases/news-details/2019/BHGE-Changes-Its-Name-to-Baker-Hughes-Company-10-17-2019/default.aspx"),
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
    # The index file records the corporate name change on August 8. Trading
    # began under GL on August 9 per OCC 45473. Move both boundaries together.
    tmk = members.ticker.eq("TMK") & members.end.eq(pd.Timestamp("2019-08-08"))
    gl = members.ticker.eq("GL") & members.start.eq(pd.Timestamp("2019-08-08"))
    if tmk.sum() == gl.sum() == 1:
        members.loc[tmk,"end"] = members.loc[gl,"start"] = pd.Timestamp("2019-08-09")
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
        # BHGE's index spell includes legacy Baker Hughes. The combined
        # issuer only began trading July 3, 2017. Exclude predecessor data.
        # https://www.sec.gov/Archives/edgar/data/1419828/000156459021007869/gs-424b2.htm
        floor = pd.Timestamp("2017-07-03") if old == "BHGE" else idx.min()
        count = observed(source, masks[old] & (idx >= floor))
        if cur != source:
            withheld[old] = "unverified membership transition"
        elif len(ids)!=1 or pd.isna(ids.iloc[0]) or ids.iloc[0]!=cik or (prior!=cik).any():
            withheld[old] = "issuer mismatch"
        elif (any(source not in f or not idx.equals(f.index) for f in frames)
              or any(old in f and f[old].notna().any() for f in frames[:3])):
            withheld[old] = "missing source or existing symbol"
        elif not count:
            withheld[old] = "no in-spell quotes"
        else:
            for frame in frames:
                frame[old] = frame[source].where(idx >= floor)
            if old == "TMK" and tmk.sum() == gl.sum() == 1:
                inp.membership.loc[tmk,"end"] = "2019-08-09"
                inp.membership.loc[gl,"start"] = "2019-08-09"
            # Only copy the reviewed issuer. Existing observations take priority.
            for key in ("facts", "insider", "text"):
                data = getattr(inp,key,None)
                if data is not None and "ticker" in data and not (data.ticker==old).any():
                    extra = data.loc[data.ticker.eq(source)].assign(ticker=old)
                    if old == "BHGE":
                        if key != "facts" or not {"start","end","filed"} <= set(extra):
                            continue
                        extra = extra[(extra.end >= floor) & (extra.filed >= floor)
                                      & (extra.start.isna() | (extra.start >= floor))]
                    if not extra.empty:
                        setattr(inp,key,pd.concat([data,extra],ignore_index=True))
            restored[old] = dict(source=source,cik=cik,observations=count)
            if old == "BHGE":
                restored[old]["partial_since"] = str(floor.date())
    return dict(recovered=len(restored), candidates=len(candidates), symbols=sorted(restored),
                missing=len(missing)-len(restored), before=len(missing), details=restored,
                withheld=withheld, unresolved=sorted(set(missing)-restored.keys()),
                through=str(idx.max().date()), verified_delisting_returns=False)
