"""The Supreme Court's own site as a permitted host (the maintainer's decision of 2026-11-15), and the two records
fetched from it: the term's list of opinions and one decision as a preliminary print.

Passing shows the host rule, the records and the standing rules agree. It does not show what the decision holds,
that the preliminary print matches the bound volume, or that anyone looked at a page.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402


class CourtSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in cls.register["sources"]}

    def test_the_host_is_permitted_in_two_spellings_and_no_other(self):
        for host in ("supremecourt.gov", "www.supremecourt.gov"):
            self.assertTrue(fs.permitted(host), host)
        for host in ("opinions.supremecourt.gov", "supremecourt.gov.example.com", "supremecourt.com", "xsupremecourt.gov",
                     "www.supremecourt.gov.", "SupremeCourt.gov", "law.cornell.edu", "www.oyez.org", "house.gov"):
            self.assertFalse(fs.permitted(host), host)
        self.assertTrue(fs._official("https://www.supremecourt.gov/opinions/slipopinion/20"))
        self.assertFalse(fs._official("http://www.supremecourt.gov/opinions/slipopinion/20"))

    def test_the_earlier_hosts_are_unchanged(self):
        for host in ("uscourts.gov", "www.wied.uscourts.gov", "uscode.house.gov", "govinfo.gov", "www.govinfo.gov"):
            self.assertTrue(fs.permitted(host), host)
        for host in ("api.govinfo.gov", "www.uscode.house.gov", "uscourts.gov.example.com"):
            self.assertFalse(fs.permitted(host), host)

    def test_the_rules_and_the_register_name_the_host_and_who_added_it(self):
        rules = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
        self.assertIn("uscourts.gov and its subdomains, uscode.house.gov, govinfo.gov and supremecourt.gov.", rules)
        self.assertIn("The last was added by the maintainer on 2026-11-15", rules)
        self.assertIn("supremecourt.gov", self.register["permitted_hosts"])
        guide = " ".join((ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())
        self.assertIn("uscode.house.gov, govinfo.gov, or supremecourt.gov.", guide)

    def test_the_host_entry_records_its_robots_file(self):
        entry = [h for h in self.register["hosts"] if h["host"] == "www.supremecourt.gov"]
        self.assertEqual(len(entry), 1)
        self.assertEqual((entry[0]["robots_url"], entry[0]["robots_status"], entry[0]["crawl_delay_seconds"]),
                         ("https://www.supremecourt.gov/robots.txt", 200, 1))
        self.assertEqual(entry[0]["robots_sha256"], "c7fde595e2d892d1d6e05ba9273c97e84b837a2259675baa7ce449c7e6ba2a22")
        first = min(row["retrieved_at_utc"] for row in self.register["sources"] if "//www.supremecourt.gov/" in row["url"])
        self.assertLessEqual(entry[0]["retrieved_at_utc"], first)

    def test_the_list_of_opinions_was_searched_for_one_docket_only(self):
        row = self.by_id["S-195"]
        self.assertEqual(row["url"], "https://www.supremecourt.gov/opinions/slipopinion/20")
        self.assertEqual((row["issuer"], row["format"], row["read_extent"], row["date_kind"]),
                         ("U.S. Supreme Court", "html", "keyword", "none_printed"))
        self.assertIn("Searched for docket 20-297 only.", row["note"])
        self.assertIn("S-196", row["note"])
        self.assertEqual(row["bytes"], 107744)
        self.assertEqual(row["sha256"], "6a4cebdbc8a511c01341cbd03da9ef738fbc2a2de7d1d226bf6906e95d6b0cbd")
        self.assertEqual(row["text_sha256"], "0c66a7c30e834de41c2795f01ab6977a533a1299dfc20b6862723ad6c2e4e2b3")

    def test_the_decision_is_recorded_as_a_preliminary_print(self):
        row = self.by_id["S-196"]
        self.assertEqual(row["url"], "https://www.supremecourt.gov/opinions/20pdf/594us2r59_197d.pdf")
        self.assertEqual((row["issuer"], row["format"], row["pages"]), ("U.S. Supreme Court", "pdf", 52))
        self.assertEqual((row["title"], row["title_source"]), ("TRANSUNION LLC v. RAMIREZ", "face"))
        self.assertEqual((row["date_printed"], row["date_kind"]), ("Decided June 25, 2021", "decision_date"))
        self.assertEqual(row["read_extent"], "part")
        note = row["note"]
        self.assertEqual(row["bytes"], 387090)
        self.assertEqual(row["sha256"], "999fb878304c48611e3eebbbabd9f9eca746849fd296c5a12a59e1f9609824b6")
        for phrase in ("preliminary print", "possible formal revision", "viewed on contact sheets",
                       "Page Proof Pending Publication", "Title and decision date from PDF p. 2.",
                       "Syllabus read."):
            self.assertIn(phrase, note)
        for trigger in ("S-195 docket row", "bytes change", "official bound copy"):
            self.assertIn(trigger, row["recheck_trigger"])
        for word in ("held", "holding", "standing", "concrete", "injury", "must", "requires"):
            self.assertNotIn(word, note.lower())

    def test_the_bound_volume_address_is_still_listed_as_not_reached(self):
        missing = "https://www.govinfo.gov/content/pkg/USREPORTS-594/pdf/USREPORTS-594-413.pdf"
        self.assertEqual([item["reason"] for item in self.register["not_reached"] if item["url"] == missing],
                         ["redirect_to_error_page"])

    def test_the_issuers_are_exactly_these_and_another_is_refused(self):
        self.assertEqual(fs.ISSUERS, ("U.S. Courts", "U.S. Code (GPO)", "U.S. Reports (GPO)", "U.S. Supreme Court",
                                      "7th Cir.", "E.D. Wis.", "W.D. Wis."))
        broken = copy.deepcopy(self.register)
        next(row for row in broken["sources"] if row["id"] == "S-196")["issuer"] = "Supreme Court of the United States"
        self.assertTrue(any("S-196: issuer must be one of" in error for error in fs.validate(broken)))

    def test_a_record_on_a_host_with_no_entry_is_refused(self):
        broken = copy.deepcopy(self.register)
        broken["hosts"] = [h for h in broken["hosts"] if h["host"] != "www.supremecourt.gov"]
        self.assertTrue(fs.validate(broken))


if __name__ == "__main__":
    unittest.main()
