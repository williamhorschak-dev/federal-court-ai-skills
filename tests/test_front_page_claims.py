"""Two things the front page tells a reader must agree with the records.

It says where the two courts' own clerk documents can be opened, and it says what a reader finds at the
starting point of a referral entry. The addresses are tied to the source register. The description of the
referral entries is tied to the recorded contacts. Nothing here opens a page: a match shows that the front
page repeats the records, not that an address still works or that a directory is current.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
README = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
# Written out by hand, apart from the data: the places where every recorded starting point is a lawyer
# directory or a member list.
DIRECTORY_ONLY = ["American Samoa", "Arkansas", "Colorado", "Iowa", "Louisiana", "Mississippi", "New Mexico",
                  "Northern Mariana Islands", "Puerto Rico", "U.S. Virgin Islands"]
NOT_A_REFERRAL_SERVICE = {
    "American Samoa": "A member list, not a referral service.",
    "Colorado": "The bar's page says it does not offer referrals.",
    "Northern Mariana Islands": "A member list in a table, not a referral service.",
}


class ClerkDocuments(unittest.TestCase):
    def test_the_front_page_links_each_clerk_document_at_its_registered_address(self):
        rows = {row["id"]: row for row in
                json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))["sources"]}
        for record, issuer, title in (("S-51", "W.D. Wis.", 'Notice to Self-Represented ("Pro Se") Parties'),
                                      ("S-16", "E.D. Wis.", "Representing Yourself")):
            with self.subTest(record=record):
                row = rows[record]
                self.assertEqual((row["issuer"], row["title"], row["title_source"]), (issuer, title, "face"))
                self.assertEqual(row["retrieved_at_utc"][:10], "2026-11-14")
                self.assertTrue(row["url"].startswith("https://www.wi%sd.uscourts.gov/" % issuer[0].lower()))
                self.assertEqual(README.count("[%s](%s)" % (title, row["url"])), 1)
                self.assertEqual(README.count(row["url"]), 1)
                self.assertEqual(README.count("source record %s" % record), 1)
        self.assertEqual((rows["S-51"]["format"], rows["S-51"]["pages"]), ("pdf", 4))
        self.assertIn("(source record S-51, a four-page PDF)", README)
        self.assertIn("Both addresses were recorded on 2026-11-14 (UTC). A court can move or replace a page.", README)

    def test_the_district_document_and_source_id_stay_together(self):
        rows = {row["id"]: row for row in
                json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))["sources"]}
        for record, district, suffix in (("S-51", "Western", " (source record S-51, a four-page PDF)"),
                                         ("S-16", "Eastern", " page (source record S-16)")):
            with self.subTest(record=record):
                row = rows[record]
                link = "[%s](%s)" % (row["title"], row["url"])
                self.assertIn("%s District's %s%s" % (district, link, suffix), README)

    def test_the_front_page_still_sends_readers_to_the_six_statements(self):
        self.assertIn("[Read the six statements and their sources]"
                      "(skills/federal-civil-filings-wi/references/clerks-office.md)", README)


class ReferralEntries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / "docs" / "referral-contacts.json").read_text(encoding="utf-8"))
        cls.places = {place["name"]: place for place in data["jurisdictions"]}

    def test_the_front_page_promises_a_starting_point_and_not_a_referral_service_everywhere(self):
        self.assertNotIn("Entries describe referral services by location", README)
        self.assertNotIn("| Referral services by location |", README)
        self.assertNotIn("[Find a service]", README)
        self.assertIn("| Referral services or lawyer directories by location | [Find a starting point]"
                      "(skills/federal-complaint-wi/references/find-a-lawyer.md) in any of the 50 states, D.C. or "
                      "five territories. In some places it is a referral service. Other entries link to a lawyer "
                      "directory, a member list, or a list of local bars or referral programs. |", README)
        self.assertIn("| Find a lawyer referral service or a lawyer directory in the place you choose |", README)
        self.assertIn("Each entry tells you whether to request a referral, look up a lawyer or find a local organization.", README)

    def test_the_records_hold_each_kind_of_starting_point_the_front_page_names(self):
        guide = ROOT / "skills/federal-complaint-wi/references/find-a-lawyer.md"
        self.assertEqual(guide.read_text(encoding="utf-8").splitlines()[0],
                         "# Find a lawyer through a referral service or directory")
        self.assertIn("[Lawyer referral services and directories](skills/federal-complaint-wi/references/find-a-lawyer.md)", README)
        self.assertEqual(len(self.places), 56)
        first = {place["first"]["kind"] for place in self.places.values()}
        self.assertEqual(first, {"referral_line", "office_line_given_for_referrals", "online_request",
                                 "service_page", "list", "directory"})
        only = sorted(name for name, place in self.places.items()
                      if {entry["kind"] for entry in [place["first"]] + place["lines"] + place["routes"]}
                      == {"directory"})
        self.assertEqual(only, DIRECTORY_ONLY)

    def test_three_entries_say_in_their_own_words_that_they_are_not_a_referral_service(self):
        reference = (ROOT / "skills" / "federal-complaint-wi" / "references" / "find-a-lawyer.md").read_text(
            encoding="utf-8")
        for name, words in NOT_A_REFERRAL_SERVICE.items():
            with self.subTest(place=name):
                self.assertIn(name, DIRECTORY_ONLY)
                self.assertTrue(self.places[name]["first"]["note"].startswith(words))
                section = reference.split("\n## %s\n" % name, 1)[1].split("\n## ", 1)[0]
                self.assertIn("- " + words, section)


if __name__ == "__main__":
    unittest.main()
