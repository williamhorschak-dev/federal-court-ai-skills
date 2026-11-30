from pathlib import Path
import unittest


class NoticeSources(unittest.TestCase):
    def test_quoted_statute_and_handout_keep_their_qualifiers(self):
        notice = (Path(__file__).resolve().parents[1] / "LEGAL_NOTICE.md").read_text(encoding="utf-8")
        paragraph = " ".join(notice.split("Federal court context:", 1)[1].split("\n\n", 1)[0].split())
        self.assertIn("by the rules of such courts, respectively, are permitted to manage and conduct causes therein", paragraph)
        self.assertIn("self-represented parties in civil actions", paragraph)
