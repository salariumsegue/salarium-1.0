from types import SimpleNamespace

import pandas as pd
import pytest

from phase3.recovery import repair


def example():
    a = pd.DataFrame({"ELV":[10.,None,20.]},index=pd.date_range("2019-01-02",periods=3))
    return SimpleNamespace(prices=a,closes=a.copy(),volume=a.copy(),split_after=a.copy(),
        cik=pd.DataFrame(dict(ticker=["ELV"],cik=["1156039"])),
        facts=pd.DataFrame(dict(ticker=["ELV"],filed=["2018-12-07"])),
        membership=pd.DataFrame([["ANTM","2002-07-25","2022-06-28"],
            ["ELV","2022-06-28",""]],columns=["ticker","start","end"]))


def test_rename_does_not_fill_gaps():
    inp=example()
    report=repair(inp)
    assert report["recovered"]==1 and report["details"]["ANTM"]["observations"]==2
    assert inp.prices.ANTM.equals(inp.prices.ELV)
    assert inp.facts.iloc[-1].filed=="2018-12-07"
    assert repair(inp)["recovered"]==0


def test_reject_unverified():
    a=example()
    a.cik.loc[0,"cik"]="5"
    assert repair(a)["missing"]==1
    a=example()
    a.membership.loc[0,"end"]="2022-06-27"
    assert repair(a)["recovered"]==0
    a=example()
    a.prices.index=pd.date_range("2020-01-01",periods=3)
    with pytest.raises(ValueError):
        repair(a)
