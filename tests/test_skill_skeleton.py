"""The first skill draft: its folder, its lookup tool, and the packaged instructions.

These tests show that the files agree with each other and with the source register, and that the lookup tool
refuses what it should. They do not show that a host chooses the skill for the right requests, or that an
assistant following SKILL.md answers well. Neither has been measured.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402
import skill_tools  # noqa: E402

NAME = "federal-civil-filings-wi"
SKILL = ROOT / "skills" / NAME
TOOL = SKILL / "scripts" / "court_forms.py"


def run_tool(*args):
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True)


class SkillFolder(unittest.TestCase):
    def test_the_skill_checker_passes_on_the_repository(self):
        self.assertEqual(skill_tools.main(["validate"]), 0)
        self.assertEqual([path.name for path in skill_tools.skill_dirs()],
                         ["federal-civil-filings", NAME, "federal-complaint-wi"])

    def test_the_manifest_lists_files_in_an_order_that_does_not_depend_on_the_platform(self):
        lines = (SKILL / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
        paths = [line.split("  ", 1)[1] for line in lines]
        self.assertEqual(paths, sorted(paths), "plain text order: capitals before lower case")
        self.assertIn("SKILL.md", paths)
        self.assertLess(paths.index("SKILL.md"), paths.index("references/courts.json"))
        self.assertNotIn("MANIFEST.sha256", paths)

    def test_front_matter_is_what_the_plan_names(self):
        front, _ = skill_tools.parse_front_matter((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(front["name"], NAME)
        self.assertEqual(front["license"], "MIT")
        self.assertEqual(front["metadata"], {"version": "unreleased"})
        self.assertIn("what that court's own material says about its clerk's office", front["description"])
        self.assertIn("official forms page", front["description"])
        self.assertNotRegex(front["description"], r"Format and review|official rules")
        self.assertLessEqual(len(front["description"]), 1024)
        self.assertIn("General information, not legal advice.", front["description"])

    def test_the_skill_says_it_is_a_draft_and_what_it_does_not_cover(self):
        text = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        for phrase in ("unreleased first draft", "which court is the case in?", "Never compute a date",
                       "Do not say which form, if any, fits", "never call a document ready to file"):
            self.assertIn(phrase, text)
        readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("Public preview. There is no stable release.", readme)
        self.assertIn("It states no filing rule, page limit or deadline", readme)

    def test_scope_includes_general_index_and_excludes_prisoner_specific_help(self):
        body = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn("A person in custody may ask for the same general forms page as any other reader.", body)
        self.assertIn("For help with a prisoner filing, decline that task and stop.", body)
        routing = (SKILL / "references/which-court.md").read_text(encoding="utf-8")
        self.assertIn("A prisoner-specific filing request | Nothing | Decline and stop", routing)

    def test_plain_language_term_is_tied_to_the_record_title(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        row = next(row for row in json.loads((ROOT / "docs/federal-sources.json")
                   .read_text(encoding="utf-8"))["sources"] if row["id"] == "S-51")
        self.assertIn("S-51", text)
        self.assertIn(row["title"], " ".join(text.split()))
        self.assertEqual((row["issuer"], row["title_source"]), ("W.D. Wis.", "face"))

    def test_the_folder_needs_nothing_outside_itself(self):
        for path in skill_tools.skill_files(SKILL):
            if path.suffix == ".py":
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?m)^\s*(?:import|from)\s+(?:yaml|requests|federal_sources|skill_tools)\b")
                self.assertNotIn("docs/federal-sources.json", text)
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / NAME
            shutil.copytree(SKILL, copy)
            result = subprocess.run([sys.executable, str(copy / "scripts" / "court_forms.py"), "--court", "WIWD"],
                                    capture_output=True, text=True, cwd=folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("https://www.wiwd.uscourts.gov/pro-se-forms.html", result.stdout)


class SkillChecker(unittest.TestCase):
    """Each broken copy must be refused."""

    def check(self, change):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(SKILL, root / "skills" / NAME)
            for name in ("LICENSE", "LEGAL_NOTICE.md"):
                shutil.copyfile(ROOT / name, root / name)
            (root / "docs").mkdir()
            (root / "docs" / "federal-sources.json").write_text("{}", encoding="utf-8")  # the notice links to it
            skill = root / "skills" / NAME
            old = (skill_tools.ROOT, skill_tools.SKILLS)
            skill_tools.ROOT, skill_tools.SKILLS = root, root / "skills"
            try:
                self.assertEqual(skill_tools.validate_skill(skill), [], "the unchanged copy must pass")
                change(skill)
                return skill_tools.validate_skill(skill)
            finally:
                skill_tools.ROOT, skill_tools.SKILLS = old

    @staticmethod
    def rewrite(path, old, new):
        text = path.read_text(encoding="utf-8")
        assert old in text, old
        path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")

    def remanifest(self, skill):
        (skill / "MANIFEST.sha256").write_text(skill_tools.manifest_text(skill), encoding="utf-8", newline="\n")

    def test_a_changed_file_without_a_new_manifest_is_refused(self):
        errors = self.check(lambda skill: self.rewrite(skill / "README.md", "unreleased", "released"))
        self.assertTrue(any("MANIFEST.sha256 does not match" in error for error in errors), errors)

    def test_a_name_that_differs_from_the_folder_is_refused(self):
        def change(skill):
            self.rewrite(skill / "SKILL.md", "name: " + NAME, "name: federal-filings")
            self.remanifest(skill)
        self.assertTrue(any("name must equal the folder name" in error for error in self.check(change)))

    def test_an_overlong_description_is_refused(self):
        def change(skill):
            self.rewrite(skill / "SKILL.md", "General information, not legal advice.", "x" * 1100)
            self.remanifest(skill)
        self.assertTrue(any("description must be 1 to 1024" in error for error in self.check(change)))

    def test_yaml_this_reader_does_not_accept_is_refused(self):
        def change(skill):
            self.rewrite(skill / "SKILL.md", "license: MIT", "license: >-\n  MIT")
            self.remanifest(skill)
        self.assertEqual(len(self.check(change)), 1)

    def test_a_notice_that_differs_from_the_root_is_refused(self):
        def change(skill):
            self.rewrite(skill / "LEGAL_NOTICE.md", "not", "now")
            self.remanifest(skill)
        self.assertTrue(any("LEGAL_NOTICE.md differs" in error for error in self.check(change)))

    def test_a_missing_license_is_refused(self):
        def change(skill):
            (skill / "LICENSE").unlink()
            self.remanifest(skill)
        self.assertTrue(any("LICENSE is missing" in error for error in self.check(change)))

    def test_a_link_that_leaves_the_skill_or_is_broken_is_refused(self):
        for target in ("../../docs/SOURCE-MAINTENANCE.md", "references/missing.md"):
            def change(skill, target=target):
                self.rewrite(skill / "SKILL.md", "(references/which-court.md)", "(%s)" % target)
                self.remanifest(skill)
            self.assertTrue(any("not a file inside the skill" in error for error in self.check(change)), target)

    def test_a_dash_is_refused(self):
        def change(skill):
            self.rewrite(skill / "references" / "which-court.md", "# Which court", "# Which court \u2014 draft")
            self.remanifest(skill)
        self.assertTrue(any("en dash or an em dash" in error for error in self.check(change)))


class CourtsAgainstTheRegister(unittest.TestCase):
    def setUp(self):
        self.rows = {row["id"]: row for row in json.loads(fs.REGISTER.read_text(encoding="utf-8"))["sources"]}
        self.courts = json.loads((SKILL / "references" / "courts.json").read_text(encoding="utf-8"))["courts"]

    def test_there_are_exactly_the_two_districts_with_their_forms_pages(self):
        self.assertEqual({court["key"]: court["forms_page"]["source_id"] for court in self.courts},
                         {"wied": "S-29", "wiwd": "S-15"})

    def test_every_forms_page_value_is_the_registers(self):
        issuers = {"wied": "E.D. Wis.", "wiwd": "W.D. Wis."}
        for court in self.courts:
            with self.subTest(court=court["key"]):
                page, row = court["forms_page"], self.rows[court["forms_page"]["source_id"]]
                self.assertEqual(row["issuer"], issuers[court["key"]])
                self.assertEqual((page["title"], page["url"]), (row["title"], row["url"]))
                self.assertEqual(page["fetched_utc"], row["retrieved_at_utc"][:10])
                self.assertEqual(page["date_printed"], row["date_printed"])
                self.assertEqual((row["title_source"], row["read_extent"]), ("face", "full"))
                for source in court["name_sources"]:
                    self.assertEqual(self.rows[source]["issuer"], issuers[court["key"]])
                    self.assertEqual(self.rows[source]["format"], "pdf")

    def test_no_accepted_name_belongs_to_both_courts(self):
        seen = {}
        for court in self.courts:
            for name in court["accepted_names"]:
                key = " ".join(name.split()).casefold()
                self.assertNotIn(key, seen)
                seen[key] = court["key"]
        self.assertEqual(len(seen), 14)


class CourtFormsTool(unittest.TestCase):
    def test_each_accepted_spelling_returns_its_courts_page(self):
        courts = json.loads((SKILL / "references" / "courts.json").read_text(encoding="utf-8"))["courts"]
        for court in courts:
            for name in court["accepted_names"] + [court["accepted_names"][2].upper(), "  " + court["accepted_names"][3] + " "]:
                with self.subTest(name=name):
                    result = run_tool("--court", name)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("Court: " + court["name"], result.stdout)
                    self.assertIn("Address: " + court["forms_page"]["url"], result.stdout)
                    self.assertIn("Source: " + court["forms_page"]["source_id"], result.stdout)
                    self.assertIn("did not check the page today", result.stdout)
                    self.assertIn("does not say which form", result.stdout)

    def test_json_output_carries_the_same_pointer(self):
        result = run_tool("--court", "E.D. Wis.", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["court_key"], data["forms_page"]["source_id"], data["checked_today"]), ("wied", "S-29", False))

    def test_everything_else_is_refused_and_no_address_is_printed(self):
        refused = ["", "   ", "Madison", "Milwaukee", "my Wisconsin case", "federal court", "Wisconsin",
                   "District of Wisconsin", "Dane County Circuit Court", "Wisconsin Court of Appeals",
                   "Northern District of Illinois", "Seventh Circuit", "26-cv-0000", "Fed. R. Civ. P. 56",
                   "Eastern District", "Eastern District of Wisconsin Bankruptcy Court",
                   "Eastern District of Wisconsin or Western District of Wisconsin", "the federal court in Madison"]
        for text in refused:
            with self.subTest(court=text):
                result = run_tool("--court", text)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("Ask the person which court the case is in", result.stderr)
                self.assertNotIn("https://", result.stderr)

    def test_a_missing_court_argument_is_a_usage_error(self):
        self.assertEqual(run_tool().returncode, 2)
        self.assertEqual(run_tool("--court", "WIED", "--list").returncode, 2)

    def test_single_court_and_json_mode(self):
        for args in (("--court", "WIED", "--court", "WIWD"),
                     ("--court=WIED", "--court=WIED"), ("--list", "--json")):
            with self.subTest(args=args):
                result = run_tool(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr)
                self.assertNotIn("https://", result.stderr)

    def test_invalid_packaged_fields_stop_before_output(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / NAME
            shutil.copytree(SKILL, copy)
            path = copy / "references" / "courts.json"
            original = path.read_text(encoding="utf-8")
            cases = (("accepted_names", "Wi"), ("accepted_names", [1]), ("accepted_names", []),
                     ("accepted_names", None), ("key", "wiwd"), ("name", None),
                     ("name_sources", []), ("name_sources", ["unknown"]),
                     ("forms_page.title", None), ("forms_page.source_id", {}),
                     ("forms_page.date_printed", False), ("forms_page.fetched_utc", "2026-02-30"),
                     ("forms_page.url", "https://"), ("forms_page.url", "https://example.invalid/page"),
                     ("schema_version", 2))
            for field, value in cases:
                with self.subTest(field=field, value=value):
                    data = json.loads(original)
                    row = data if field == "schema_version" else data["courts"][0]
                    if field.startswith("forms_page."):
                        row = row["forms_page"]
                    row[field.split(".")[-1]] = value
                    path.write_text(json.dumps(data), encoding="utf-8")
                    result = subprocess.run([sys.executable, str(copy / "scripts" / "court_forms.py"),
                                             "--court", "WIWD", "--json"], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("data problem", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertNotIn("https://", result.stderr)

    def test_a_broken_data_file_exits_one(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / NAME
            shutil.copytree(SKILL, copy)
            (copy / "references" / "courts.json").write_text("{}", encoding="utf-8")
            result = subprocess.run([sys.executable, str(copy / "scripts" / "court_forms.py"), "--court", "WIED"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("data problem", result.stderr)


if __name__ == "__main__":
    unittest.main()
