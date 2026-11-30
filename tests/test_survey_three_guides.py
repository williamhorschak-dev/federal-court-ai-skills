"""Check what the register says about the reading of the two districts' non-prisoner complaint guides.

Reading itself is self-reported. These tests pin the file each record is of, who is said to have read it, and
the limits recorded for both guides. They adopt no statement from either guide.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "S-71": ("E.D. Wis.", 18, 726641, "1e275b84ec694a277873f3e5eac561ca866ee493abbb0931d221f665302b2d48", "part"),
    "S-72": ("W.D. Wis.", 24, 811919, "0f940ecd31306bf389b793d853f585178e6835772f74c52df7dd5bd9f5d9d2d3", "part"),
}


class ThirdSurveyGuides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        register = json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in register["sources"]}
        adopted = json.loads((ROOT / "docs" / "adopted-statements.json").read_text(encoding="utf-8"))
        cls.adopted_source_ids = {statement["source_id"] for statement in adopted["statements"]}

    def test_each_record_is_of_the_same_file_as_before(self):
        for identifier, (issuer, pages, size, digest, extent) in FILES.items():
            with self.subTest(record=identifier):
                row = self.by_id[identifier]
                self.assertEqual((row["issuer"], row["pages"], row["bytes"], row["sha256"], row["read_extent"]),
                                 (issuer, pages, size, digest, extent))
                self.assertIsNone(row["legally_reviewed_at"])

    def test_each_note_attributes_the_reading_and_claims_none_for_the_maintainer(self):
        for identifier, (issuer, pages, size, digest, extent) in FILES.items():
            with self.subTest(record=identifier):
                note = self.by_id[identifier]["note"]
                self.assertIn("The recording model reports reading the text layer of all %d pages on 2026-11-15." % pages, note)
                self.assertIn("No maintainer reading recorded.", note)
                self.assertNotIn("by keyword", note)
                self.assertLessEqual(len(note), 400)

    def test_the_guide_notes_preserve_the_reported_limits(self):
        expected = {
            "S-71": (
                "Guide, complaint form, fee request, e-notice consent and two examples. "
                "The recording model reports reading the text layer of all 18 pages on 2026-11-15. "
                "The visual pointers on PDF pp. 17 to 18 were not individually verified in that reading. "
                "Guide p. 5 has the notice on AI tools and the fee statement. No maintainer reading recorded. "
                "File metadata: modified 2026-06-12."
            ),
            "S-72": (
                "Pro se notice, checklist, guide, complaint form, fee request and two examples. "
                "The recording model reports reading the text layer of all 24 pages on 2026-11-15. "
                "On PDF pp. 11 to 13 only the footers extract. The maps were viewed at low resolution "
                "and county names were not read. No maintainer reading recorded. File metadata: 2023-07-17."
            ),
        }
        for identifier, note in expected.items():
            with self.subTest(record=identifier):
                self.assertEqual(self.by_id[identifier]["note"], note)

    def test_no_statement_is_adopted_from_either_guide(self):
        for identifier in FILES:
            self.assertNotIn(identifier, self.adopted_source_ids)


if __name__ == "__main__":
    unittest.main()
