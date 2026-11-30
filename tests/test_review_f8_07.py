from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skill_tools


class InstalledNotice(unittest.TestCase):
    def test_copy_names_the_source_register_and_has_no_dead_repository_link(self):
        self.assertEqual(len(skill_tools.skill_dirs()), 3)
        for skill in skill_tools.skill_dirs():
            with self.subTest(skill=skill.name):
                self.assertEqual(skill_tools.notice_links_outside(skill), [])
                self.assertIn("the project repository's `docs/federal-sources.json`",
                              (skill / "LEGAL_NOTICE.md").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "docs" / "federal-sources.json").is_file())
