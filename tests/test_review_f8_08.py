from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skill_tools


class EmptyTree(unittest.TestCase):
    def test_no_discoverable_skill_reports_failure(self):
        import shutil
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "skills" / "synthetic-skill").mkdir(parents=True)
            script = root / "scripts" / "skill_tools.py"
            shutil.copyfile(ROOT / "scripts" / script.name, script)
            for command in ("validate", "manifest"):
                run = subprocess.run([sys.executable, str(script), command], capture_output=True, text=True)
                self.assertEqual(run.returncode, 1, command)
                self.assertIn("no skill folder", run.stderr)
