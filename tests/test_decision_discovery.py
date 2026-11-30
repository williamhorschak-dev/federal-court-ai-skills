"""Check the provenance of the first registered circuit decision.

These tests compare the register, discovery record and guide with values checked
against private receipts in review. They do not read those receipts, contact a
court, enforce network permissions or establish the decision's legal authority.
"""
import json
import posixpath
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MEDIA_HOST = "media.ca7.uscourts.gov"
FORM_URL = "https://media.ca7.uscourts.gov/opinion.html"
PROGRAM = "https://media.ca7.uscourts.gov/cgi-bin/OpinionsWeb/processWebInputExternal.pl"
DISPLAY_URL = PROGRAM + "?Submit=Display&Path=Y2019/D06-04/C:17-3162:J:Barrett:aut:T:fnOp:N:2350363:S:0"
HISTORICAL_QUERY = (
    PROGRAM + "?Time=any&startDate=2019-01-01&endDate=2019-12-31&Author=any"
    "&AuthorName=Barrett&authorIncludeDate=yes&Case=any&CaseYear=&CaseNum="
    "&OpsOnly=yes&Submit=Submit&RssJudgeName=Brennan"
)
DECISION_SHA256 = "e0db7d9bf9ff08b118a2e097180d21b2360712393e22a78af1089cee853630f5"
QUERY_SHA256 = "2c0e5a4ae71b922b09cae6aaca43514baaf44ba0c8d375c515b5d9742d306820"


def padded(case_number):
    year, number = case_number.split("-")
    return "%s-%05d" % (year, int(number))


class DecisionDiscovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((ROOT / "docs" / "decision-discovery.json").read_bytes().decode("ascii"))
        cls.register = json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in cls.register["sources"]}
        cls.registered = {row["url"] for row in cls.register["sources"]}
        cls.not_reached = {row["url"] for row in cls.register["not_reached"]}
        cls.guide = (ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8")
        (cls.entry,) = [item for item in cls.record["decisions"] if item["source_id"] == "S-198"]

    def test_the_first_discovery_record_is_identified_and_linked(self):
        self.assertEqual(self.record["schema_version"], 1)
        self.assertEqual((self.entry["source_id"], self.entry["court"]), ("S-198", "7th Cir."))
        self.assertIn("docs/decision-discovery.json", self.guide)

    def test_the_lead_form_and_decision_refer_to_the_intended_records(self):
        form = self.entry["search_form"]
        self.assertEqual(self.entry["lead"]["source_id"], "S-196")
        self.assertEqual((form["linked_from_source_id"], form["source_id"]), ("S-08", "S-197"))
        for identifier in ("S-08", "S-196", "S-197", "S-198"):
            self.assertIn(identifier, self.by_id)
        capture = self.by_id["S-197"]
        self.assertEqual((capture["issuer"], capture["read_extent"]), ("7th Cir.", "part"))
        self.assertEqual((capture["title_source"], capture["title"]),
                         ("face", "Court access to Opinions and Nonprecedential Dispositive Orders"))
        self.assertEqual((capture["retrieved_at_utc"], capture["bytes"]), ("2026-11-15T18:41:25Z", 6886))
        self.assertEqual(capture["sha256"], "c1e7b32b613444964257c19e907dda9b30c02d1eb79f1aafa2414746f8cd2a70")
        self.assertEqual(capture["text_sha256"], "290224a277c0bf20370b6eecd5c0d56e1869f82e04f94bf2a6a27d6ea0b4a088")

    def test_the_registered_decision_is_the_document_the_selected_row_links(self):
        row = self.entry["selected_row"]
        decision = self.by_id[self.entry["source_id"]]
        self.assertEqual(urljoin(self.entry["query"]["url"], row["href"]), row["resolved_url"])
        self.assertEqual(row["resolved_url"], DISPLAY_URL)
        self.assertEqual(decision["url"], DISPLAY_URL)
        self.assertEqual((decision["bytes"], decision["sha256"], decision["pages"], decision["format"]),
                         (264965, DECISION_SHA256, 25, "pdf"))
        self.assertEqual((decision["date_kind"], decision["date_printed"]), ("decision_date", "Decided June 4, 2019"))
        self.assertEqual(decision["retrieved_at_utc"], "2026-11-15T18:52:03Z")
        self.assertEqual((decision["issuer"], decision["read_extent"]), ("7th Cir.", "full"))
        self.assertIsNone(decision["legally_reviewed_at"])

    def test_the_selected_row_matches_the_capture_and_the_package_lead(self):
        row = self.entry["selected_row"]
        self.assertEqual((row["case_number"], row["caption"], row["case_type"], row["filed"], row["document"], row["author_cell"]),
                         ("17-3162", "Paula Casillas v. Madison Avenue Associates, Inc", "civil", "06/04/2019", "Final Opinion", "Barrett"))
        number = row["case_number"]
        self.assertEqual(self.entry["case_number"], number)
        self.assertEqual(re.findall(r"/C:(\d\d-\d+):", row["resolved_url"]), [number])
        self.assertEqual(self.entry["other_official_package"]["package_url"],
                         "https://www.govinfo.gov/app/details/USCOURTS-ca7-" + padded(number))
        self.assertTrue(self.by_id["S-198"]["title"].startswith("No. %s " % number))

    def test_the_registered_opinions_program_targets_are_reviewed_displays(self):
        # On this particular CGI route only the captured display is registered.
        # Static pages, other routes and other hosts may have their own parameters.
        # The fixture does not grant permission to request any address.
        program_path = urlsplit(PROGRAM).path
        program_targets = {}
        for row in self.register["sources"]:
            address = urlsplit(row["url"])
            if address.hostname == MEDIA_HOST and posixpath.normpath(unquote(address.path)) == program_path:
                program_targets[row["id"]] = row["url"]
        self.assertEqual(program_targets, {"S-198": DISPLAY_URL})
        self.assertEqual(self.by_id["S-197"]["url"], FORM_URL)
        query = self.entry["query"]
        self.assertEqual(query["url"], HISTORICAL_QUERY)
        self.assertNotIn(query["url"], self.registered)
        self.assertNotIn(query["url"], self.not_reached)
        self.assertIn("Exclude this query from routine live checks.", query["label"])
        self.assertIn("Sent once, on the maintainer's word", query["authority"])
        self.assertEqual((query["bytes"], query["sha256"], query["captured_at_utc"]),
                         (19089, QUERY_SHA256, "2026-11-15T18:50:06Z"))

    def test_the_counts_do_not_claim_more_than_was_returned(self):
        query = self.entry["query"]
        self.assertEqual((query["document_rows"], query["distinct_case_numbers"]), (44, 43))
        self.assertIn("The other 43 rows of the search response were not screened.", self.entry["not_done"])
        self.assertIn("No search for later treatment of this decision has been made.", self.entry["not_done"])

    def test_the_held_script_and_lists_retain_their_capture_values(self):
        script = self.entry["search_form"]["script"]
        package = self.entry["other_official_package"]
        index = package["index"]
        year = package["year_list"]
        self.assertEqual(script["url"], "https://media.ca7.uscourts.gov/webAppResources/OpinionsWeb/opinion.js")
        self.assertEqual((script["bytes"], script["sha256"]),
                         (1883, "29e5a0f3876548ec728089c8f3d5aba577098d8976f392728925bf18b5d1a471"))
        self.assertEqual(index["url"], "https://www.govinfo.gov/sitemap/USCOURTS_sitemap_index.xml")
        self.assertEqual((index["bytes"], index["sha256"], index["sitemaps_listed"]),
                         (588289, "b012f288a89d17d8af3fe71beed09a41f09bc5d24a22f6d075f192a6cdf1f4f0", 3684))
        self.assertEqual((index["ca7_years"], index["wiwd_years"], index["wied_sitemaps"]),
                         ("2007 to 2026", "1986, 1992, 1995, 1999 and 2007 to 2026", 0))
        self.assertEqual(year["url"], "https://www.govinfo.gov/sitemap/USCOURTS/USCOURTS_ca7_2019_sitemap.xml")
        self.assertEqual((year["bytes"], year["sha256"], year["package_addresses"]),
                         (193343, "c7c9b963e10d8fc1db36a48a902dea2239f2066d68fdb78eebb551d683ea2dfa", 1021))
        self.assertEqual(package["package_last_modified_in_list"], "2019-06-05T21:16:00.092Z")
        self.assertIs(package["fetched"], False)
        self.assertIn("not the decision date", package["limit"])

    def test_the_lead_is_two_citations_in_a_held_source_and_no_more(self):
        lead = self.entry["lead"]
        self.assertEqual(lead["writing"], "Opinion of the Court")
        citations = [(c["reporter_page"], c["cites"], c["names_the_author"]) for c in lead["citations"]]
        self.assertEqual(citations, [(423, "926 F. 3d 329, 333", True), (441, "926 F. 3d 329, 338", False)])
        self.assertIn("do not show how the cited decision has been treated since", lead["limit"])

    def test_the_new_host_has_a_robots_reading_and_the_decision_note_states_its_limits(self):
        (host,) = [h for h in self.register["hosts"] if h["host"] == MEDIA_HOST]
        self.assertEqual(host["robots_url"], "https://media.ca7.uscourts.gov/robots.txt")
        self.assertEqual(host["retrieved_at_utc"], "2026-11-15T18:41:22Z")
        self.assertEqual((host["robots_status"], host["robots_sha256"], host["crawl_delay_seconds"]), (404, None, None))
        note = self.by_id["S-198"]["note"]
        for phrase in ("149 ASCII bytes and one line feed precede the PDF header.", "Hash covers the whole response.",
                       "Dissent from denial of en banc consideration pp. 18 to 25.", "viewing five reduced sheets",
                       "Extracted text omits italic emphasis.", "No maintainer reading recorded.", "Version and later treatment unchecked."):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, note)

    def test_the_allowed_routine_check_is_recorded_with_its_limits(self):
        guide = " ".join(self.guide.split())
        self.assertIn("On 2026-11-15 the maintainer allowed routine checks to request S-198 at its recorded display "
                      "address after the host's robots check, with at most one retry on a transient failure.", guide)
        self.assertIn("That covers no search, no followed redirect and no other address of that program.", guide)
        self.assertIn("That authorization does not cover another query.", guide)
        self.assertNotIn("deferred the repeat-request decision", guide)
        trigger = self.by_id["S-198"]["recheck_trigger"]
        self.assertIn("as the maintainer allowed on 2026-11-15", trigger)
        self.assertIn("They send no search.", trigger)
        self.assertNotIn("If routine checks are authorized", trigger)


if __name__ == "__main__":
    unittest.main()
