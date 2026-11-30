"""The third survey's first records, fetched 2026-11-15: four sections of title 28 on jurisdiction and venue,
and one subchapter of title 15.

Passing shows the records are present and agree with each other. It does not show that anyone read the
sections, that the saved bodies match these hashes, or that any of the text is current law.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.govinfo.gov/content/pkg/USCODE-2024-title28/html/USCODE-2024-title28-partIV-"
EXPECTED = {
    "S-185": ("chap85-sec1331.htm", "Sec. 1331 - Federal question", "part"),
    "S-186": ("chap85-sec1332.htm", "Sec. 1332 - Diversity of citizenship; amount in controversy; costs", "part"),
    "S-187": ("chap85-sec1367.htm", "Sec. 1367 - Supplemental jurisdiction", "full"),
    "S-188": ("chap87-sec1391.htm", "Sec. 1391 - Venue generally", "part"),
}


class ThirdSurveyStatutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.register = json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in cls.register["sources"]}

    def test_the_four_sections_are_recorded_as_fetched(self):
        for identifier, (tail, title, extent) in EXPECTED.items():
            with self.subTest(record=identifier):
                row = self.by_id[identifier]
                self.assertEqual(row["url"], BASE + tail)
                self.assertEqual((row["title"], row["title_source"]), (title, "face"))
                self.assertEqual((row["issuer"], row["format"], row["pages"]), ("U.S. Code (GPO)", "html", None))
                self.assertEqual((row["date_printed"], row["date_kind"]), ("United States Code, 2024 Edition", "edition"))
                self.assertEqual(row["read_extent"], extent)
                self.assertTrue(row["retrieved_at_utc"].startswith("2026-11-15T"))
                self.assertIsNone(row["legally_reviewed_at"])

    def test_the_recorded_reading_limits_match_the_reviewed_notes(self):
        notes = {
            "S-185": "28 U.S.C. 1331. The section's text and its notes were read on screen; "
                     "one amendment note was read only in part.",
            "S-186": "28 U.S.C. 1332. The section's text, subsections (a) to (e) and the source credit, "
                     "was read. The notes after it were not read.",
            "S-187": "28 U.S.C. 1367. The section's text and the notes after it were read.",
            "S-188": "28 U.S.C. 1391. The section's text, subsections (a) to (g) and the source credit, "
                     "was read. The notes after it were not read.",
        }
        for identifier, wording in notes.items():
            with self.subTest(record=identifier):
                self.assertEqual(self.by_id[identifier]["note"], wording)

    def test_the_method_says_when_and_how_they_were_fetched(self):
        self.assertIn("Records from S-161 on: later runs to 2026-11-15, no short gap on either clock.",
                      self.register["method"])
        self.assertIn("one retry on transient failure", self.register["method"])
        self.assertLessEqual(len(self.register["method"]), 1000)

    def test_the_consumer_statute_is_recorded_as_one_file_read_in_part(self):
        row = self.by_id["S-189"]
        self.assertEqual(row["url"], "https://www.govinfo.gov/content/pkg/USCODE-2024-title15/html/"
                                     "USCODE-2024-title15-chap41-subchapV.htm")
        self.assertEqual((row["title"], row["title_source"]), ("SUBCHAPTER V - DEBT COLLECTION PRACTICES", "face"))
        self.assertEqual((row["date_printed"], row["date_kind"]), ("United States Code, 2024 Edition", "edition"))
        self.assertEqual(row["read_extent"], "part")
        self.assertTrue(row["retrieved_at_utc"].startswith("2026-11-15T"))
        self.assertEqual(row["note"],
                         "15 U.S.C. 1692 to 1692p, title 15, chapter 41, in one file. "
                         "The text of sections 1692, 1692a to 1692k and 1692n was read. "
                         "Sections 1692l, 1692m, 1692o and 1692p were not read, "
                         "and no note after any section was read.")
        self.assertIsNone(row["legally_reviewed_at"])

    def test_no_two_records_share_an_address(self):
        addresses = [row["url"] for row in self.register["sources"]]
        self.assertEqual(len(addresses), len(set(addresses)))


if __name__ == "__main__":
    unittest.main()
