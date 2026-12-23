"""Discovery inputs. No forward-return columns used."""
from pathlib import Path
import pandas as pd
import numpy as np
from innovation.collect import CACHE,EXTRA
from lab.discovery.panel import _asof, MAX_AGE_DAYS
from phase3.sectors import FILE

# Frozen strongest absolute training contrast per operating target (2010–14).
RULES={
  "growth": {
    "terms": [
      [
        "rnd",
        "<=",
        0.5590412020683289
      ],
      [
        "net_income",
        "<=",
        0.6034546792507172
      ],
      [
        "gross_profit",
        ">",
        0.30299805104732513
      ]
    ],
    "training": {
      "matches": 56,
      "mean": -0.1502677198867048,
      "years": 4
    }
  },
  "margin_change": {
    "terms": [
      [
        "operating_income",
        "<=",
        0.37705133855342865
      ],
      [
        "net_income",
        "<=",
        0.08829435333609581
      ]
    ],
    "training": {
      "matches": 71,
      "mean": 0.20908040406485506,
      "years": 5
    }
  },
  "cash_change": {
    "terms": [
      [
        "cfo",
        ">",
        0.870791882276535
      ],
      [
        "operating_income",
        "<=",
        0.9039929807186127
      ]
    ],
    "training": {
      "matches": 54,
      "mean": -0.21213511326379,
      "years": 4
    }
  }
}
# Separate vintage fitted only on FY2010–12 transitions known before July 2014.
EARLY={
  "growth": {
    "terms": [
      [
        "operating_income",
        "<=",
        0.8027290999889374
      ],
      [
        "capex",
        "<=",
        0.9339821040630341
      ],
      [
        "rnd",
        ">",
        0.6578947603702545
      ]
    ],
    "training": {
      "years": 3,
      "matches": 41,
      "mean": 0.18651251612438835
    }
  },
  "margin_change": {
    "terms": [
      [
        "operating_income",
        ">",
        0.12102224677801132
      ],
      [
        "net_income",
        ">",
        0.6159178614616394
      ],
      [
        "buybacks",
        "<=",
        0.8050437569618225
      ]
    ],
    "training": {
      "years": 3,
      "matches": 90,
      "mean": -0.14088568142140648
    }
  },
  "cash_change": {
    "terms": [
      [
        "cfo",
        "<=",
        0.233447827398777
      ],
      [
        "net_income",
        ">",
        0.25802139937877655
      ]
    ],
    "training": {
      "years": 3,
      "matches": 60,
      "mean": 0.2100924011613253
    }
  }
}


def path_score(p,sales,rule):
    margins=[]
    for field,op,cut in rule["terms"]:
        rank=(p[field]/sales).groupby(p.date).rank(pct=True)
        margins.append(rank-cut if op==">" else cut-rank)
    return np.sign(rule["training"]["mean"])*pd.concat(margins,axis=1).min(axis=1,skipna=False)


def vintage(p,sales,name,lag):
    first=pd.Timestamp("2014-07-01")+pd.Timedelta(days=lag)
    switch=pd.Timestamp("2016-07-01")+pd.Timedelta(days=lag)
    old=path_score(p,sales,EARLY[name])
    new=path_score(p,sales,RULES[name])
    return new.where(p.date>=switch,old).where(p.date>=first)


IDEAS={
    "industry_rd_productivity": ("innovation","Gross profit change per prior R&D dollar relative to industry peers."),
    "industry_rd_value": ("innovation","Industry-relative R&D productivity combined with gross profit yield."),
    "industry_gross_yield": ("valuation","Gross profit per market dollar relative to industry peers."),
    "research_growth": ("agents","Sales growth path using the training direction available at each date."),
    "research_margin_change": ("agents","Operating margin path using the training direction available at each date."),
    "research_cash_change": ("agents","Cash conversion path using the training direction available at each date."),
    "cash_backing": ("quality","Operating cash generation relative to gross profit."),
    "reinvestment_surplus": ("capital","Cash left after capital expenditure relative to revenue."),
    "operating_leverage": ("operations","Change in operating profit less prior margin times sales growth in dollars, scaled by prior sales."),
    "gross_margin_gain": ("pricing","Improvement in gross margin versus the previous fiscal year."),
    "asset_light_growth": ("operations","Sales growth less asset growth."),
    "liquid_buffer": ("funding","Cash remaining after current liabilities relative to total assets."),
    "industry_cash_yield": ("valuation","Operating cash yield relative to industry peers."),
    "industry_capital_efficiency": ("capital","Industry-relative operating income per dollar of assets."),
    "common_distribution": ("capital","Reported common dividends plus common buybacks per market dollar."),
    "debt_service_buffer": ("funding", "Greater operating cash flow per dollar of liabilities may reduce refinancing pressure."),
    "lottery_avoidance": ("attention", "Avoid large single-day winners over the last month if demand for lottery payoffs inflates prices."),
    "stress_resilience": ("downside", "Stocks preserving value on the weakest market days may face less forced selling."),
    "liquidity_recovery": ("liquidity", "Falling absolute price moves per dollar traded may signal declining execution costs."),
    "volume_pressure": ("flows", "Heavy trading on down days relative to up days may reflect temporary liquidation pressure.")
}


def peers(x,p):
    groups=x.groupby([p.date,p.industry])
    return (groups.rank(pct=True)-.5).where(groups.transform("count")>=3)


def industry(p,mapping,lag):
    sic=pd.read_csv(FILE,parse_dates=["filed"])
    sic["known"]=sic.filed+pd.Timedelta(days=1+lag)
    key=p[["date","ticker"]].copy()
    key["row"]=np.arange(len(p))
    key["cik"]=pd.to_numeric(key.ticker.map(mapping.set_index("ticker").cik),errors="coerce").fillna(-1).astype("int64")
    m=pd.merge_asof(key.sort_values("date"),sic.sort_values("known"),left_on="date",right_on="known",
                    by="cik",tolerance=pd.Timedelta(days=730)).sort_values("row")
    return (m.sic.where(m.sic.between(100,9899))//100).to_numpy()


def trailing_mechanisms(p, inp):
    """Fixed windows ending at the signal close. Missing days never become zero returns."""
    prices = inp.prices
    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
    dollars = inp.closes * inp.volume
    dollars = dollars.where(dollars > 0).replace([np.inf, -np.inf], np.nan)
    rows = []
    for date, group in p.groupby("date"):
        i = prices.index.get_loc(date) + 1
        r = returns.iloc[max(0, i - 126):i]
        month = r.tail(21)
        value = dollars.reindex(index=month.index, columns=month.columns).where(month.notna())
        # Demand for highly skewed outcomes, independent of the sign of monthly momentum.
        out = pd.DataFrame({"lottery_avoidance": -month.max().where(month.count() == 21)})
        out["stress_resilience"] = np.nan
        if "SPY" in r and r.SPY.count() == 126:
            worst = r.loc[r.SPY.nsmallest(25).index]
            out["stress_resilience"] = worst.mean().where(worst.count() == 25)
        impact = r.tail(84).abs() / dollars.reindex(index=r.tail(84).index, columns=r.columns)
        old, recent = impact.iloc[:-21], impact.tail(21)
        ratio = old.median() / recent.median().where(recent.median() > 0)
        out["liquidity_recovery"] = ratio.where((old.count() >= 60) & (recent.count() >= 20))
        pressure = -(np.sign(month) * value).sum() / value.sum().where(value.sum() > 0)
        out["volume_pressure"] = pressure.where(value.count() == 21)
        selected = out.reindex(group.ticker)
        selected.index = group.index
        rows.append(selected)
    return pd.concat(rows).reindex(p.index)


def enrichment(p,inp,lag):
    p=p.copy()
    p=p.join(trailing_mechanisms(p,inp))
    p["debt_service_buffer"]=p.cfo/p.liabilities.where(p.liabilities>0)
    p["industry"]=industry(p,inp.cik,lag)
    extra=pd.read_json(CACHE,orient="split",convert_dates=False)
    extra=extra[extra.tag.isin(EXTRA)].copy()
    extra=extra[extra.ticker.map(inp.cik.set_index("ticker").cik).astype(str)==extra.cik.astype(str)]
    extra["field"]=extra.tag.map(EXTRA)
    for c in ("filed","end"):
        extra[c]=pd.to_datetime(extra[c])
    data=_asof(extra,p[["ticker","date"]],lag,MAX_AGE_DAYS,"sec_")
    p=p.join(data)
    def pos(x):
        return x.where(x>0)
    sales=pos(p.revenue)
    prev=pos(p.prev_revenue)
    cap=pos(p.market_cap)
    p["industry_rd_productivity"]=peers((p.gross_profit-p.prev_gross_profit)/pos(p.prev_rnd),p)
    p["industry_gross_yield"]=peers(p.gross_profit/cap,p)
    p["industry_rd_value"]=(p.industry_rd_productivity+p.industry_gross_yield)/2
    for name in RULES:
        p["research_"+name]=vintage(p,sales,name,lag)
    p["cash_backing"]=p.cfo/pos(p.gross_profit)
    p["reinvestment_surplus"]=(p.cfo-p.capex)/sales
    p["operating_leverage"]=(p.operating_income-p.prev_operating_income*sales/prev)/prev
    p["gross_margin_gain"]=p.gross_profit/sales-p.prev_gross_profit/prev
    p["asset_light_growth"]=sales/prev-p.assets/pos(p.prev_assets)
    p["liquid_buffer"]=(p.cash-p.current_liabilities)/pos(p.assets)
    p["industry_cash_yield"]=peers(p.cfo/cap,p)
    p["industry_capital_efficiency"]=peers(p.operating_income/pos(p.assets),p)
    p["common_distribution"]=(p.sec_common_dividends+p.buybacks)/cap
    return p


def readiness(panel):
    result={}
    for key in IDEAS:
        if key not in panel:
            continue
        g=panel[key].replace([np.inf,-np.inf],np.nan).groupby(panel.date)
        result[key]=int(((g.count()>=50)&(g.nunique()>1)).sum())
    return result
