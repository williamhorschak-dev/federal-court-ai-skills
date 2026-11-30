from pathlib import Path
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/federal-civil-filings-wi"

class ClerkDispatch(unittest.TestCase):
    def test_each_covered_district_routes_by_request(self):
        guide = (SKILL / "references/which-court.md").read_text(encoding="utf-8")
        rows = [line for line in guide.splitlines() if line.startswith("| United States District Court")]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIn("Choose the section of SKILL.md for the request", row)
            self.assertIn("clerk's office", row)
        self.assertNotIn("every task except finding the forms page", guide)
        directions = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn('Name the Western District notice and keep the word "may" when reporting what staff may do, including the examples.', directions)
        self.assertNotIn("Once the court is one of the two districts, look up its forms page", directions)
        self.assertNotIn("what was given (the page and its source)", directions)
        self.assertNotIn("none beyond the two forms pages", directions)
        self.assertIn("Outside a clerk-only reply, give the forms page if the court is established", directions)
