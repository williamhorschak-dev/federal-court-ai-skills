"""Check the published extent and attribution of the survey. Reading itself is self-reported."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ("S-190", "S-191", "S-192", "S-193", "S-194", "S-196")


class ThirdSurveyReading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        register = json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in register["sources"]}
        cls.guide = " ".join((ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())

    def test_the_pamphlet_record_lists_the_rules_read(self):
        row = self.by_id["S-50"]
        self.assertEqual(row["read_extent"], "part")
        self.assertIn("The recording model later reported reading Rules 8, 9 and 12 in full.", row["note"])
        self.assertIn("5(d), 5.2, 6(a)(1) and (d), 7, 10, 11(a) and (b), 56(c), 83, and the Rule 84 line.", row["note"])

    def test_each_decision_records_partial_reading_and_attributes_the_excerpts(self):
        for identifier in DECISIONS:
            with self.subTest(record=identifier):
                row = self.by_id[identifier]
                self.assertEqual(row["read_extent"], "part")
                extra = " and pp. 568 and 571" if identifier == "S-190" else ""
                expected = ("A delegate supplied excerpts. The recording model reports reading them"
                            + extra + ". No maintainer reading recorded.")
                self.assertTrue(row["note"].endswith(expected), row["note"])

    def test_each_decision_keeps_the_survey_distinct_from_legal_review(self):
        for identifier in DECISIONS:
            with self.subTest(record=identifier):
                self.assertIsNone(self.by_id[identifier]["legally_reviewed_at"])

    def test_the_guide_requires_personal_reading_and_limits_the_checkers_claim(self):
        for phrase in ("each delegate listed every PDF page as read",
                       "A match does not establish printed wording, attribution or complete reading.",
                       "The proposer must personally read the complete official decision",
                       "Check the version and subsequent treatment",
                       "They cannot satisfy the proposer's reading requirement."):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.guide)


if __name__ == "__main__":
    unittest.main()
