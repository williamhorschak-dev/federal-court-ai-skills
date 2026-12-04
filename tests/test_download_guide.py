"""The download guide must not put a date on the files a reader opens today.

The guide links files on `main`, which change. It also links one fixed archive, the edition first
published. A date belongs with that archive or with the words "first published", and never in a sentence
that links a file on `main`. Nothing here opens a page: a match shows what the guide says, not that a link
works or that the archive is the edition of that day.
"""
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs" / "DOWNLOADS.md").read_text(encoding="utf-8")
FIRST_EDITION = "1cc4776d8a2a0bf5ab4a93ef57baea3d4fa91858"
ARCHIVE = "https://github.com/williamhorschak-dev/federal-court-ai-skills/archive/%s.zip" % FIRST_EDITION
DATE = "November 30"
CURRENT = ("](../skills/federal-complaint-wi/references/complaint-outline.md)",
           "](../skills/federal-complaint-wi/references/find-a-lawyer.md)")


class DownloadGuide(unittest.TestCase):
    def test_the_first_publication_date_stays_with_the_fixed_edition(self):
        sentences = re.split(r"(?<=[.!?])\s+", " ".join(GUIDE.split()))
        dated = [sentence for sentence in sentences if DATE in sentence]
        self.assertEqual(len(dated), 2)
        for sentence in dated:
            with self.subTest(sentence=sentence[:60]):
                self.assertTrue("first published" in sentence or ARCHIVE in sentence)
                self.assertNotIn("](../", sentence)
        self.assertEqual(GUIDE.count(ARCHIVE), 1)
        self.assertEqual(len(re.findall(r"\b20\d\d\b", GUIDE)), 1, "one year, in the first publication sentence")

    def test_the_guide_says_the_linked_files_are_the_current_ones(self):
        opening = GUIDE.replace("\r\n", "\n").split("\n\n")[1]
        for link in CURRENT:
            self.assertEqual(opening.count(link), 1)
        self.assertIn("Both links open the files as they are on `main` now.", opening)
        self.assertIn("its files have changed since", opening)


if __name__ == "__main__":
    unittest.main()
