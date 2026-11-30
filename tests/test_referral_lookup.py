"""Exercise the read-only referral lookup through the same command used in the README."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import referral_reference as tool


def lookup(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = tool.main(["show", *args])
    return status, out.getvalue(), err.getvalue()


class ReferralLookup(unittest.TestCase):
    def test_every_place_matches_its_published_section(self):
        directory = tool.REFERENCE.read_text(encoding="utf-8")
        data = json.loads(tool.DATA.read_text(encoding="utf-8"))
        for place in data["jurisdictions"]:
            name = place["name"]
            with self.subTest(place=name):
                status, out, err = lookup(name.lower())
                self.assertEqual((status, err), (0, ""))
                heading = "## " + name + "\n"
                section = directory.split(heading)[1].split("\n## ", 1)[0].rstrip()
                self.assertTrue(out.startswith(heading + section + "\n\nRecorded on "))
                self.assertEqual(out.splitlines().count(heading.strip()), 1)
                self.assertEqual(sum(line.startswith("## ") for line in out.splitlines()), 1)
                self.assertIn(data["read_on"], out)
                self.assertIn("Nobody called any number", out)
                self.assertIn(data["fallback"]["url"], out)

    def test_lookup_is_read_only_and_validates_the_packaged_guide(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "contacts.json"
            guide = Path(tmp) / "reference.md"
            original = tool.DATA.read_bytes(), tool.REFERENCE.read_bytes()
            data.write_bytes(original[0])
            guide.write_bytes(original[1])
            with patch.object(tool, "DATA", data), patch.object(tool, "REFERENCE", guide):
                with tool.edit_lock():
                    self.assertEqual(lookup("  nEW   jERsEy ")[0], 0)
                self.assertEqual((data.read_bytes(), guide.read_bytes()), original)
                guide.write_text("out of date", encoding="utf-8")
                status, out, err = lookup("Ohio")
                self.assertEqual((status, out), (1, ""))
                self.assertIn("reference differs", err)
                self.assertEqual(guide.read_text(encoding="utf-8"), "out of date")

    def test_ambiguous_or_missing_place_prints_no_contacts(self):
        for args, expected in [(("Washington County",), 1), (("",), 1), ((), 2), (("New", "Jersey"), 2)]:
            with self.subTest(args=args):
                status, out, err = lookup(*args)
                self.assertEqual((status, out), (expected, ""))
                self.assertTrue(err)
