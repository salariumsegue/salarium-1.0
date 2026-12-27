import unittest

from lab.discovery.event_agent import propose


def block(*rows):
    return dict(zip(("form", "filingDate", "accessionNumber", "items"), zip(*rows)))


def source(recent, old=None):
    files = [] if not old else [
        dict(name="CIK0000000001-submissions-001.json", filingFrom="2010-01-01",
             filingTo="2018-01-01", filingCount=len(old["form"]))]
    root = {"cik": 1, "filings": {"recent": recent, "files": files}}
    return {"CIK0000000001.json": root, "CIK0000000001-submissions-001.json": old}.__getitem__


class TestEventAgent(unittest.TestCase):
    def test_original_filing_date_and_unique_accessions(self):
        base = ("8-K", "2017-01-01", "a", "4.02, 9.01")
        recent = block(base, ("8-K/A", "2018-01-02", "b", "4.02"),
                       ("8-K", "2020-01-01", "c", "2.05"),
                       ("8-K", "2018-01-01", "d", "2.05,2.06"))
        old = block(base, ("8-K", "2012-01-01", "e", "2.06"),
                    ("8-K", "2011-12-31", "f", "4.02"))
        r = propose([1, 2], source(recent, old))
        self.assertEqual(r["inspected"], {"1": 3})
        self.assertIn("2", r["deferred"])
        self.assertEqual([x["mechanism"] for x in r["events"]], ["impairment", "reliability", "mixed"])
        self.assertEqual([p["direction"] for p in r["proposals"]], [-1, -1])

    def test_no_partial_evidence_from_incomplete_archive_or_missing_items(self):
        good = block(("8-K", "2016-10-01", "a", "2.05"))
        self.assertEqual(propose([1], source(good))["proposals"][0]["direction"], 1)
        for items in ([], [""], [None], ["4.02"]):
            old = dict(good, items=items)
            r = propose([1], source(good, old))
            self.assertEqual(r["events"], [])
            self.assertIn("1", r["deferred"])
