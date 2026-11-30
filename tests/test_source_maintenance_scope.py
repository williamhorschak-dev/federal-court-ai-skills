from pathlib import Path
import unittest

class MaintenanceScope(unittest.TestCase):
    def test_guide_separates_automated_hash_check_from_human_review(self):
        guide = " ".join((Path(__file__).resolve().parents[1] / "docs/SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())
        self.assertNotIn("No skill exists here yet", guide)
        self.assertNotIn("fails until the statement is read again", guide)
        self.assertIn("cannot establish that anyone reread the passage", guide)
