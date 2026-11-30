"""The private test downloads: the packaging command and the issue form settings.

The packaging job archives one skill folder by its tree. Archived that way, the repository's attributes file
does not apply, so a Git installation that converts line endings on output writes files that fail the skill's
own manifest. The command therefore turns that conversion off. These tests run the command with the
conversion forced on, and check that the workflow carries the same command and packages every skill folder.

They do not run the workflow, and they do not show that a download installs or works in any host.
"""
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "validate.yml"
ISSUE_CONFIG = ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml"
SAFE = ["-c", "core.autocrlf=false"]


def committed_skills():
    listed = subprocess.run(["git", "ls-tree", "-d", "--name-only", "HEAD", "skills/"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.split()
    return sorted(name.split("/", 1)[1] for name in listed)


def archive(name, options):
    """The packaging command for one skill, run where Git is told to convert line endings on output."""
    env = dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.autocrlf", GIT_CONFIG_VALUE_0="true")
    done = subprocess.run(["git", *options, "archive", "--format=zip", "--prefix=%s/" % name,
                           "HEAD:skills/%s" % name], cwd=ROOT, env=env, capture_output=True, check=True)
    return zipfile.ZipFile(io.BytesIO(done.stdout))


def mismatches(package, name):
    """Manifest entries whose file in the package has another hash, and whether the file list is the manifest's."""
    manifest = package.read("%s/MANIFEST.sha256" % name).decode("utf-8")
    entries = [line.split("  ", 1) for line in manifest.splitlines()]
    files = sorted(item.filename for item in package.infolist() if not item.is_dir())
    expected = sorted(["%s/MANIFEST.sha256" % name] + ["%s/%s" % (name, path) for _, path in entries])
    wrong = [path for digest, path in entries
             if hashlib.sha256(package.read("%s/%s" % (name, path))).hexdigest() != digest]
    return wrong, files == expected


class PackagingCommand(unittest.TestCase):
    def test_each_committed_skill_packages_to_files_that_pass_its_own_manifest(self):
        names = committed_skills()
        self.assertTrue(names)
        for name in names:
            with self.subTest(skill=name):
                wrong, same_files = mismatches(archive(name, SAFE), name)
                self.assertEqual(wrong, [])
                self.assertTrue(same_files, "the package holds exactly the manifest's files and the manifest")

    def test_without_the_setting_the_same_command_makes_a_package_that_fails(self):
        # The control. If this stops failing, the conversion is no longer being forced and the test above
        # shows nothing.
        name = committed_skills()[0]
        wrong, _ = mismatches(archive(name, []), name)
        self.assertTrue(wrong, "with conversion on and the setting absent, some file must fail the manifest")

    def test_the_workflow_runs_that_command_for_every_skill_folder(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        commands = re.findall(r"^\s*git\b[^\n]*\barchive\b[^\n]*$", text, re.M)
        self.assertEqual(len(commands), 1)
        self.assertIn("git -c core.autocrlf=false archive --format=zip", commands[0])
        self.assertIn('"HEAD:skills/$SKILL"', text)
        matrix = re.search(r"^\s*skill: \[([^\]\n]*)\]$", text, re.M)
        self.assertIsNotNone(matrix)
        packaged = sorted(name.strip() for name in matrix.group(1).split(","))
        on_disk = sorted(path.name for path in (ROOT / "skills").iterdir() if path.is_dir())
        self.assertEqual(packaged, on_disk)
        self.assertEqual(packaged, committed_skills())


class IssueForm(unittest.TestCase):
    def test_a_blank_issue_cannot_be_opened(self):
        self.assertEqual(ISSUE_CONFIG.read_text(encoding="utf-8"), "blank_issues_enabled: false\n")
        self.assertTrue((ISSUE_CONFIG.parent / "technical.yml").is_file())


if __name__ == "__main__":
    unittest.main()
