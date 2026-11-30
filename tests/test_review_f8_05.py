from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skill_tools


class FrontMatter(unittest.TestCase):
    def test_plain_text_and_reserved_values(self):
        for value in ("yes", "NO", "On", "null", "~", "42", "2026-11-14", ".NaN", "pointer:",
                      "word\tword", "- word", "? word"):
            with self.subTest(value=value), self.assertRaises(skill_tools.FrontMatterError):
                skill_tools.parse_front_matter("---\ndescription: " + value + "\n---\nBody")
        data, _ = skill_tools.parse_front_matter("---\r\ndescription: Read this.\r\n---\r\nBody")
        self.assertEqual(data["description"], "Read this.")

    def test_mapping_keys_are_text(self):
        with self.assertRaises(skill_tools.FrontMatterError):
            skill_tools.parse_front_matter('---\nmetadata:\n  yes: "word"\n---\nBody')
