import json
from urllib.error import HTTPError
from zipfile import ZipFile

from lab import ingest as api


def example():
    def row(value):
        return dict(form="10-K",fp="FY",start="2025-01-01",end="2025-12-31",
                    filed="2026-02-07",accn="0000000001-26-000002",val=value)
    values = dict(Assets=450,Liabilities=170,NetIncomeLoss=52,
                  NetCashProvidedByUsedInOperatingActivities=120,Revenues=280,OperatingIncomeLoss=64)
    return dict(cik=1,facts={"us-gaap":{k:{"units":{"USD":[row(v)]}} for k,v in values.items()}})


def test_ingestion_dates_and_statement_matching():
    payload=example()
    assert not api.reports(payload,1,"2026-02-06")
    rows=api.reports(payload,1,"2026-02-10")
    assert len(rows)==1 and rows[0]["cfo"]==120 and rows[0]["capex"] is None
    payload["facts"]["us-gaap"]["Revenues"]["units"]["USD"][0]["accn"]="0000000001-26-000003"
    assert api.reports(payload,1,"2026-02-10")[0]["revenue"] is None


def test_archive_preserves_last_good_on_provider_pause(tmp_path,monkeypatch):
    for name in ["SEED","CACHE","REPORT"]:
        monkeypatch.setattr(api,name,tmp_path/name)
    api.write(api.SEED,{"issuers":{"X":1}})
    with ZipFile(tmp_path/"sample.zip","w") as z:
        z.writestr("CIK0000000001.json",json.dumps(example()))
    result=api.refresh("2026-03-02","",tmp_path/"sample.zip")
    assert result["updated"]==1 and result["latest_filing"]=="2026-02-07"
    saved=api.CACHE.read_bytes()
    calls=[]
    def fail(*args,**kwargs):
        calls.append(1)
        raise HTTPError(api.URL,403,"not permitted",{},None)
    for _ in range(2):
        assert api.refresh("2026-03-03","agent",fetch=fail)["http"]==403
    assert len(calls)==1 and api.CACHE.read_bytes()==saved
