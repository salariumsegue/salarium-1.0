"""Offline, descriptive patent impact pilot. Never emit market features."""
from pathlib import Path
import json
import numpy as np
from scipy.stats import rankdata

SOURCE = "https://www2.census.gov/library/working-papers/2025/adrm/ces/CES-WP-25-21.pdf#page=64"
# Table A.9 intersection with Salarium's pilot, thousands. Firm-level
# PERMNO, patents, external five-year citations, KPST breakthroughs.
ROWS = {
    "IBM": (12490, 116.3, 258.4, 10.8),
    "GE": (12060, 52.0, 102.4, 1.5),
    "INTC": (59328, 42.0, 110.6, 3.2),
    "MSFT": (10107, 41.0, 183.5, 6.0),
    "MU": (53613, 26.2, 67.8, 1.8),
    "QCOM": (77178, 25.2, 62.0, 1.9),
    "TXN": (15579, 22.9, 80.2, 2.3),
    "HON": (10145, 20.2, 58.7, 0.7),
    "AAPL": (14593, 17.6, 71.6, 0.8),
}


def correlations(issuers):
    # Remove linear association of both ranks with historical scale.
    a = np.array([[r[k] for k in ("grants_per_billion", "patents_k",
                  "external_citations_k", "breakthroughs_k")] for r in issuers.values()])
    if len(a) < 6:
        raise ValueError("Too few matched issuers")
    x = rankdata(a, axis=0)
    z = np.column_stack([np.ones(len(a)), x[:, 1]])
    y = x[:, [0, 2, 3]]
    e = y - z @ np.linalg.lstsq(z, y, rcond=None)[0]
    if min(e.std(axis=0)) < 1e-10:
        raise ValueError("Degenerate ranks")
    return dict(citations=float(np.corrcoef(y.T)[0,1]),
                citations_partial=float(np.corrcoef(e.T)[0,1]),
                breakthroughs=float(np.corrcoef(y.T)[0,2]),
                breakthroughs_partial=float(np.corrcoef(e.T)[0,2]))


def pilot(patents):
    joined = {}
    for ticker, (permno, grants, cites, breakthroughs) in ROWS.items():
        data = patents["issuers"].get(ticker, {})
        rd = data.get("rd_2015_usd")
        if not rd or rd <= 0 or not data.get("grants_2016"):
            continue
        joined[ticker] = dict(permno=permno, patents_k=grants,
            external_citations_k=cites, breakthroughs_k=breakthroughs,
            grants_per_billion=data["grants_2016"]*1e9/rd)
    return dict(sources=[SOURCE, patents["source"]], issuers=joined, matched=len(joined),
                scope="Cross-period, selected firms. No stock-return inference.",
                caveat="A.9 patent totals cover 1977–2017. Five-year quality measures end in 2011. Neither measures quality of 2016 grants. Partial ranks adjust only approximately for historical scale.",
                promotion=False, spearman=correlations(joined),
                omit={t:correlations({k:v for k,v in joined.items() if k!=t}) for t in joined})


if __name__ == "__main__":
    folder = Path(__file__).parent
    result = pilot(json.loads((folder/"evidence.json").read_text())["patents"])
    (folder/"citations.json").write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
