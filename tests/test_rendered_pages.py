"""Marks that rendered pages show and text layers do not carry (rendering pass of 2026-11-14).

Each note below was written from a rendered page of the saved body with the hash given here. The bodies are kept
outside the repository, so these checks tie each note to the hash it was read from: if a record's hash changes, the
mark has to be looked at again.
"""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402

MARKS = (
    ("S-50", "bd8705fc038d87e4fe222a7ea2e4324222c9430e2373fce56826bd2dfa2f8baf",
     ("GPO graphic AUTHENTICATED U.S. GOVERNMENT INFORMATION", "lettering is absent from the text layer")),
    ("S-56", "a6f417607a71c05a3a54df68a43ec67e691dcf276c46a415e78038ae4f9305f4",
     ("GPO graphic AUTHENTICATED U.S. GOVERNMENT INFORMATION", "lettering is absent from the text layer")),
    ("S-67", None, ("filing stamp on page 1",)),
    ("S-118", "2f5161109e4f5df2fb7ce10e2386f799722774dc134f183fa6a5e9001da7d0f1",
     ("faint filing stamp", "238 handwritten beside DOC NO", "appears to read 93 DEC 7", "misc 175")),
    ("S-119", "220603465f046e7c989aa86bc059bff595f31dec99b1551207358631ab903885",
     ("filing stamp with docket number 142 handwritten", "OCT 1, an illegible character, 1982",
      "CASE NUMBER box has a handwritten entry ending in 175")),
    ("S-120", "f20460bed32b0c48ed244c56c067bb44854c026727574fb4fd9add159367873a",
     ("filing stamp on page 1 reads 2009 DEC -7",)),
    ("S-121", "dc45a6e633b6ac52c24781c0bd53aa9db5de0f358ef8a98ab0f9fa105b9ba175",
     ("#347 is handwritten at the top of page 1",)),
)


class RenderedPageMarks(unittest.TestCase):
    def setUp(self):
        register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))
        self.rows = {row["id"]: row for row in register["sources"]}

    def test_each_mark_is_in_the_note_of_the_body_it_was_read_from(self):
        for record_id, digest, phrases in MARKS:
            with self.subTest(row=record_id):
                row = self.rows[record_id]
                self.assertEqual(row["format"], "pdf")
                if digest is not None:
                    self.assertEqual(row["sha256"], digest)
                for phrase in phrases:
                    self.assertIn(phrase, row["note"])

    def test_a_stamp_does_not_replace_the_entered_date(self):
        expected = {
            "S-118": "Entered this 6th day of December, 1993.",
            "S-119": "Entered this 13th day of October, 1982.",
            "S-120": "Entered this 7th day of December, 2009.",
            "S-121": "Entered this 1st day of May, 2018.",
        }
        for record_id, printed in expected.items():
            with self.subTest(row=record_id):
                self.assertEqual((self.rows[record_id]["date_printed"], self.rows[record_id]["date_kind"]), (printed, "entry"))

    def test_s56_distinguishes_the_two_extraction_results(self):
        note = self.rows["S-56"]["note"]
        self.assertIn("The first survey read the cover as an image. Its tool could not extract the text", note)
        self.assertIn("PyMuPDF later found words on 72 of the 80 PDF pages", note)
        self.assertEqual(self.rows["S-56"]["pages"], 80)

    def test_s152_keeps_the_link_label_and_records_the_distinct_face_heading(self):
        row = self.rows["S-152"]
        self.assertEqual(row["sha256"], "59c33061ee249afaf9e22d37501c19ac7231303d0865918307e1fe157898af4c")
        self.assertEqual(row["title_source"], "link_label")
        self.assertIn("the title is the link label", row["note"])
        self.assertIn("AFFIDAVIT ACCOMPANYING MOTION FOR PERMISSION TO APPEAL IN FORMA PAUPERIS", row["note"])
        self.assertIn("district caption renders differently in Poppler and MuPDF", row["note"])


if __name__ == "__main__":
    unittest.main()
