"""The third survey's Supreme Court records: five files of the United States Reports, fetched 2026-11-15, and
the three additions to the register's closed lists that they needed.

Passing shows the records are present and agree with each other, and that the validator still refuses what is
outside its lists. It does not show that anyone looked at a page, that the saved files match these hashes, what
any decision holds, or whether it is still followed.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402

EXPECTED = {
    "S-190": ("504", "555", "LUJAN, SECRETARY OF THE INTERIOR v. DEFENDERS OF WILDLIFE et al.", "Decided June 12, 1992", 52),
    "S-191": ("550", "544", "BELL ATLANTIC CORP. et al. v. TWOMBLY et al.", "Decided May 21, 2007", 54),
    "S-192": ("556", "662", "ASHCROFT, FORMER ATTORNEY GENERAL, et al. v. IQBAL et al.", "Decided May 18, 2009", 39),
    "S-193": ("572", "118", "LEXMARK INTERNATIONAL, INC. v. STATIC CONTROL COMPONENTS, INC.", "Decided March 25, 2014", 23),
    "S-194": ("578", "330", "SPOKEO, INC. v. ROBINS", "Decided May 16, 2016", 25),
}
FILE_EVIDENCE = {
    "S-190": (329041, "7478fdb265a1c57c8c61cea884d31d202de16c6805e7ea77dad7341bd6ac4229", "2026-11-15T15:44:21Z"),
    "S-191": (421290, "3719678410be0a77b350180f7166b632e714e4b4d370630bdb926cf841ae5dce", "2026-11-15T15:44:30Z"),
    "S-192": (338931, "2be797fcea6ce1593748aee4e642f6332c393ba6dde3b52660148c279d6c8efe", "2026-11-15T15:44:24Z"),
    "S-193": (343022, "aaccee4422fca1fcb610fd0a2cbfc2d3c1261ed6519f5e3a6ce5d0f735a688e9", "2026-11-15T15:44:27Z"),
    "S-194": (325367, "ed9ce6b7f66a8b636912c386a701c2fb1277219c6c29636eee48fb92257eff6f", "2026-11-15T15:44:33Z"),
}
MISSING = "https://www.govinfo.gov/content/pkg/USREPORTS-594/pdf/USREPORTS-594-413.pdf"


class ThirdSurveyReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in cls.register["sources"]}

    def test_the_five_files_are_recorded_as_fetched_and_rendered(self):
        for identifier, (volume, page, title, decided, pages) in EXPECTED.items():
            with self.subTest(record=identifier):
                row = self.by_id[identifier]
                self.assertEqual(row["url"], "https://www.govinfo.gov/content/pkg/USREPORTS-%s/pdf/USREPORTS-%s-%s.pdf"
                                 % (volume, volume, page))
                self.assertEqual((row["issuer"], row["format"], row["pages"]), ("U.S. Reports (GPO)", "pdf", pages))
                self.assertEqual((row["title"], row["title_source"]), (title, "face"))
                self.assertEqual((row["date_printed"], row["date_kind"]), (decided, "decision_date"))
                self.assertEqual(row["read_extent"], "part")
                self.assertIsNone(row["text_sha256"])
                self.assertIsNone(row["legally_reviewed_at"])
                self.assertEqual((row["bytes"], row["sha256"], row["retrieved_at_utc"]), FILE_EVIDENCE[identifier])

    def test_the_notes_keep_the_reviewed_evidence_scope(self):
        for identifier, (volume, page, title, decided, pages) in EXPECTED.items():
            with self.subTest(record=identifier):
                expected = (f"{volume} U.S. {page}. The decision date is printed beside the argument date. "
                            f"All {pages} pages were rendered and inspected on contact sheets. "
                            "The first page has the GPO signature mark outside the text layer. "
                            "The original survey did not verify the signature. The syllabus was read. ")
                self.assertTrue(self.by_id[identifier]["note"].startswith(expected))

    def test_the_volume_that_was_not_received_is_listed_as_not_reached(self):
        entry = [item for item in self.register["not_reached"] if item["url"] == MISSING]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["reason"], "redirect_to_error_page")
        self.assertIn("302", entry[0]["note"])
        self.assertNotIn(MISSING, [row["url"] for row in self.register["sources"]])

    def test_the_lists_gained_exactly_these_three_values(self):
        self.assertIn("U.S. Reports (GPO)", fs.ISSUERS)
        self.assertIn("decision_date", fs.DATE_KINDS)
        self.assertEqual(len(fs.DATE_KINDS), 12)
        self.assertEqual(fs.REASONS, ("http_404", "redirect_to_http", "script_redirect", "redirect_to_error_page",
                                      "robots_disallow", "robots_unavailable"))

    def test_values_outside_the_lists_are_still_refused(self):
        for field, value in (("issuer", "U.S. Reports"), ("issuer", "Supreme Court"), ("date_kind", "decided")):  # near misses
            with self.subTest(field=field, value=value):
                broken = copy.deepcopy(self.register)
                next(row for row in broken["sources"] if row["id"] == "S-190")[field] = value
                self.assertTrue(any("S-190: %s must be one of" % field in error for error in fs.validate(broken)))
        broken = copy.deepcopy(self.register)
        next(item for item in broken["not_reached"] if item["url"] == MISSING)["reason"] = "error_page"
        self.assertTrue(any("reason must be one of" in error for error in fs.validate(broken)))


if __name__ == "__main__":
    unittest.main()
