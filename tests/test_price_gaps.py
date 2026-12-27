import unittest

from scripts.audit_price_gaps import reconcile


def sample():
    members = [{"ticker": name, "end": ""} for name in ("CSRA", "CELG", "WFM", "OLD", "NEW")]
    manifest = {"generated": "later", "membership_since": "2010-01-01", "tickers": 5,
                "prices": {"tickers": 2, "missing": ["CELG", "WFM", "OLD", "NEW"]}}
    prior = {"inputs": "earlier", "recovery": {"through": "2019-12-31", "missing": 3,
             "unresolved": ["CSRA", "CELG", "WFM"], "symbols": ["OLD"]}}
    archive = {"checked": ["CSRA", "WFM"], "events": {"CELG": ["2019-11-20", 50, "cash"]},
               "details": {"CSRA": dict(overlap=551, agreement=.98, last="2018-04-03"),
                           "WFM": dict(overlap=99, agreement=1, last="2017-08-25")}}
    return manifest, prior, archive, members


class PriceGapTest(unittest.TestCase):
    def test_separate_symbol_counts_and_block_incomplete_cash_evidence(self):
        result = reconcile(*sample())
        assert not result["admitted"]
        assert result["summary"]["priced_members"] == 1
        assert result["summary"]["prior_gaps_with_provider_series"] == 1
        assert result["summary"]["both_missing"] == 2
        rows = {row["ticker"]: row for row in result["rows"]}
        assert rows["CSRA"]["calendar_gap_days"] == 0
        assert rows["CSRA"]["task"] == "verify_terminal_basis"
        assert rows["WFM"]["task"] == "cross_check_cash_exit_history"
        assert "cash_per_share" not in rows["CELG"]
        assert rows["OLD"]["task"] == "recheck_previous_alias"
        assert rows["NEW"]["task"] == "outside_previous_gap_list"


    def test_benchmark_and_development_boundaries(self):
        manifest, prior, archive, members = sample()
        manifest["prices"]["tickers"] -= 1
        with self.assertRaisesRegex(ValueError, "benchmark"):
            reconcile(manifest, prior, archive, members)
        manifest["prices"]["tickers"] += 1
        archive["details"]["CSRA"]["last"] = "2020-01-02"
        with self.assertRaisesRegex(ValueError, "period"):
            reconcile(manifest, prior, archive, members)
