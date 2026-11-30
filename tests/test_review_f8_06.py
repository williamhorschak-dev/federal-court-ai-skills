from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skill_tools


class LocalLinks(unittest.TestCase):
    def test_supported_targets_in_a_skill(self):
        from tempfile import TemporaryDirectory
        import shutil
        with TemporaryDirectory() as tmp:
            source = ROOT / "skills" / "federal-civil-filings-wi"
            skill = Path(tmp) / source.name
            shutil.copytree(source, skill)
            (skill / "space file.md").touch()
            readme = skill / "README.md"
            good = ('[X](<README.md>)\n[X](space%20file.md)\n'
                    '```md\n[X](sample.md)\n```\n')
            for sample, broken in ((good, False), ("[X][id]\n[id]: missing.md", True),
                                   ('[X](missing.md "Title")', True), ("![X](missing.md)", True),
                                   ("[X](readme.md)", True), ("[X](references)", True),
                                   (r"[X](references\which-court.md)", True)):
                with self.subTest(sample=sample):
                    readme.write_text(sample, encoding="utf-8")
                    (skill / "MANIFEST.sha256").write_text(skill_tools.manifest_text(skill), encoding="utf-8")
                    self.assertEqual(bool(skill_tools.validate_skill(skill)), broken)
