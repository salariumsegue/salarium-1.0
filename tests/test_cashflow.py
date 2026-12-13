from lab.cashflow import factors


def test_only_known_same_filing_cashflow():
    r = dict(filed="2026-05-02", end="2025-12-31", cfo=11, assets=50, income=6, accession="test")
    d = {"X":dict(cik=1,retrieved="2026-05-02",annual=[r])}
    def run(day):
        return factors(d,{"X":1},["X"],day)
    assert not run("2026-05-02")
    assert run("2026-05-03")["X"]["conversion"] == .1
    assert not run("2028-01-01")
    d["X"]["retrieved"]="2026-05-04"
    assert not run("2026-05-03")
    r["cfo"]=None
    assert not run("2026-05-05")
