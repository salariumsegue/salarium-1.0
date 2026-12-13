import pandas as pd
import pytest
from scripts.audit_secondary_prices import extract


def test_secondary_prices_respect_spells():
    raw=b"date,Name,close,volume\n2015-01-02,A,10,300\n2015-01-05,A,11,500\n"
    members=pd.DataFrame([dict(ticker="A",start="2014-01-01",end="2015-01-05")])
    assert list(extract(raw,members,{"A"}).close)==[10]
    assert extract(raw,members,{"B"}).empty
    with pytest.raises(ValueError):
        extract(raw+b"2015-01-02,A,22,20\n",members,{"A"})
