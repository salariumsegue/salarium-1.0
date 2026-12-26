from types import SimpleNamespace
import json

import pandas as pd
import pytest

from lab.discovery.disclosures import augment, enrich_disclosures, support


def source(rows):
    f = pd.DataFrame(rows, columns=["field","kind","start","end","filed","val"])
    for key in ("start","end","filed"):
        f[key] = pd.to_datetime(f[key])
    return SimpleNamespace(facts=f.assign(ticker="A"), cik=pd.DataFrame({"ticker":["A"],"cik":["123"]}))


def panel(*dates):
    return pd.DataFrame(dict(ticker="A", date=pd.to_datetime(list(dates)), assets=40.,
                             market_cap=100., member_count=2, rnd=None, dividends=None, buybacks=None))


def test_delayed_quarters_and_reported_zeros():
    rows = [("rnd","quarter","2017-01-01","2017-03-31","2017-05-04",1),
            ("rnd","quarter","2017-04-01","2017-06-30","2017-08-04",2),
            ("rnd","quarter","2017-07-01","2017-09-30","2017-11-04",3),
            ("rnd","quarter","2017-10-01","2017-12-31","2018-02-05",4),
            ("buybacks","annual","2017-01-01","2017-12-31","2018-02-04",0),
            ("dividends","ytd9","2017-01-01","2017-09-30","2017-11-04",6),
            ("dividends","quarter","2017-10-01","2017-12-31","2018-02-06",2)]
    inp = source(rows)
    original = inp.facts.copy()
    stats = augment(inp, None)
    assert stats["buybacks"]["explicit_zeros"] == 1
    assert stats["rnd"]["reconstructed"] == 1
    pd.testing.assert_frame_equal(inp.facts, original)
    frame = panel("2018-02-05","2018-02-06","2018-02-07","2019-06-03")
    out = enrich_disclosures(frame, inp)
    assert pd.isna(out.ttm_rnd[0]) and out.ttm_rnd[1] == 10
    assert out.ttm_buybacks[0] == 0 and pd.isna(out.reported_payout_yield[1])
    assert out.reported_payout_yield[2] == pytest.approx(.08)
    assert out.research_intensity_strict[2] == .25
    assert pd.isna(out.ttm_rnd[3])
    assert enrich_disclosures(frame, inp, 90).ttm_rnd.isna().all()
    assert support(out)["ttm_rnd"] == dict(coverage=.25, new_stock_months=2)
    json.dumps(stats, allow_nan=False)
    # Missing middle quarter cannot be assumed to be zero.
    gap = source(rows[:1]+rows[2:])
    augment(gap, None)
    assert enrich_disclosures(frame, gap).ttm_rnd.isna().all()


def test_cache_filters_other_issuers_and_misaligned_payouts(tmp_path):
    inp = source([("rnd","annual","2017-01-01","2017-12-31","2018-02-04",8),
                  ("dividends","annual","2017-01-01","2017-12-31","2018-02-04",3)])
    cache = tmp_path / "sample.json"
    pd.DataFrame(dict(ticker="A",cik=[999,123,123,123],
                      tag=["PaymentsForRepurchaseOfCommonStock","PaymentsForRepurchaseOfCommonStock",
                           "ResearchAndDevelopmentExpense","PaymentsOfDividendsCommonStock"],
                      start=["2017-01-01","2016-10-01","2017-01-01","2017-01-01"],
                      end=["2017-12-31","2017-09-30","2017-12-31","2017-12-31"],
                      filed=["2018-03-01"]*4,val=[12,2,300,4])).to_json(cache, orient="split")
    augment(inp,cache)
    out=enrich_disclosures(panel("2018-03-02"),inp)
    assert out.ttm_rnd[0]==8 and out.ttm_buybacks[0]==2 and out.ttm_dividends[0]==3
    assert pd.isna(out.reported_payout_yield[0])
