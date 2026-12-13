"""Build an as-of SIC panel from SEC quarterly submission metadata."""
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
import time
import requests
import pandas as pd
from lab.sec_agent import user_agent

FILE = Path("data/phase3/sic.csv")


def acquire():
    ids = pd.read_csv("data/phase2/inputs/cik_map.csv").cik.dropna().astype(int)
    frames = []
    for year in range(2011,2020):
        for quarter in (1,3):
            url = f"https://www.sec.gov/files/dera/data/financial-statement-data-sets/{year}q{quarter}.zip"
            response = requests.get(url,headers={"User-Agent":user_agent()},timeout=90)
            if response.status_code in (403,429):
                raise ValueError("SEC paused access")
            response.raise_for_status()
            with ZipFile(BytesIO(response.content)) as z:
                with z.open(next(n for n in z.namelist() if n.lower().endswith("sub.txt"))) as f:
                    frame = pd.read_csv(f,sep="\t",encoding="latin1",usecols=["cik","filed","sic"])
            frames.append(frame[frame.cik.isin(ids)].dropna())
            time.sleep(.5)
    data = pd.concat(frames).astype(int).drop_duplicates()
    data["filed"] = pd.to_datetime(data.filed.astype(str),format="%Y%m%d")
    FILE.parent.mkdir(parents=True,exist_ok=True)
    data.sort_values(["filed","cik","sic"]).to_csv(FILE,index=False)


def sector(sic):
    if not 100 <= sic < 10000:
        return None
    for upper, label in [(1000,"Agriculture"),(1500,"Mining"),(1800,"Construction"),
                         (2000,None),(4000,"Manufacturing"),(5000,"Transport and utilities"),
                         (5200,"Wholesale"),(6000,"Retail"),(6800,"Finance and real estate"),
                         (7000,None),(9000,"Services"),(9900,"Public administration")]:
        if sic < upper:
            return label
    return None


def assign(panel, mapping):
    data = pd.read_csv(FILE,parse_dates=["filed"])
    ids = mapping[["ticker","cik"]].drop_duplicates("ticker").copy()
    ids["cik"] = pd.to_numeric(ids.cik,errors="coerce").fillna(-1).astype("int64")
    keys = panel[["ticker","date"]].merge(ids,how="left",on="ticker")
    keys["cik"] = keys.cik.fillna(-1).astype("int64")
    rows = pd.merge_asof(keys.sort_values("date"),data.sort_values("filed"),by="cik",
                         left_on="date",right_on="filed",allow_exact_matches=False,
                         tolerance=pd.Timedelta(days=730))
    return rows.sort_values(["date","ticker"]).sic.map(sector).to_numpy()
