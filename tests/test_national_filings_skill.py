"""The national filings skill: its data, its tool, its copies and its national statements must agree with the records.

The saved sources are kept outside the repository, so nothing here can check a passage against a source.
These tests tie every value the skill states to the source register, tie each national statement to the hash
of the source it was read from and to wording pinned here, and exercise the lookup tool, including what it
must refuse.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402
import skill_tools  # noqa: E402

NAME = "federal-civil-filings"
FROZEN = ROOT / "skills" / "federal-civil-filings-wi"
SKILL = ROOT / "skills" / NAME
TOOL = SKILL / "scripts" / "federal_forms.py"
FORM_IDS = ["S-52", "S-63"] + ["S-%d" % number for number in range(82, 108)]
# Reviewed wording proposed on 2026-11-22. The adoption date takes effect on the maintainer's merge.
ADOPTED_ON = "2026-11-23"
READ_ON = "2026-11-23"
ADOPTED = {
    "N1": "The federal courts' national forms page says national court forms can be used in all federal courts.",
    "N2": ("The national forms page says each federal court maintains its own local court forms, and tells readers to "
           "use the Federal Court Finder to find a federal court and its local court forms."),
    "N3": ("The page for the Complaint for a Civil Case says a form may call for more or less information than a "
           "particular court requires."),
    "N4": ("The page for the Complaint for a Civil Case says no form provides legal advice, and that following a form "
           "does not guarantee that any pleading is legally or factually correct or sufficient."),
    "N5": ("The page for the Complaint for a Civil Case says the forms do not give any guidance on when certain kinds "
           "of pleadings or claims or defenses have to be raised, or who has to be sued."),
}
SOURCE_OF = {"N1": "S-14", "N2": "S-14", "N3": "S-52", "N4": "S-52", "N5": "S-52"}
# SHA-256 of each statement's supporting passages joined by a line feed, as read on 2026-11-22 from the kept
# bodies whose hashes equal the register's. These identify the reviewed passages independently of the record.
REVIEWED_SUPPORT = {
    "N1": "81b884f1417c7f9413cadaf6a51d002e891471e47c3242b7d11c4c78ef8eda3f",
    "N2": "a85b2d729e0fb4c0bd157978bd7623fc61f670c647060eb84f9c5ad31b2302ae",
    "N3": "fcb60abbdd16c68294cfdf4e27be0dbe24b9b57de50a12c4402f99679484bc4b",
    "N4": "4668c94e3e99dfd5f29df4ec96777528d7e7d765b714ba3d71c26e56164c0ba2",
    "N5": "85d58d3835528e636ce11dbd0da20dc6020dec8a61b8e97c7ffeb5e08def2d32",
}


def load_tool():
    spec = importlib.util.spec_from_file_location("federal_forms_under_test", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(tool, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = tool.main(list(args))
        except SystemExit as stop:
            status = stop.code
    return status, out.getvalue(), err.getvalue()


def flat(text):
    return " ".join(text.split())


class Folder(unittest.TestCase):
    def test_the_skill_checker_passes_and_the_folder_holds_exactly_these_files(self):
        self.assertEqual(skill_tools.validate_skill(SKILL), [])
        files = [path.relative_to(SKILL).as_posix() for path in skill_tools.skill_files(SKILL)]
        self.assertEqual(files, ["LEGAL_NOTICE.md", "LICENSE", "MANIFEST.sha256", "README.md", "SKILL.md",
                                 "references/clerks-office.md", "references/courts.json",
                                 "references/national-forms.json", "references/national-forms.md",
                                 "references/which-court.md", "scripts/federal_forms.py"])

    def test_front_matter_names_the_national_scope_and_stays_a_draft(self):
        front, _ = skill_tools.parse_front_matter((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual((front["name"], front["license"], front["metadata"]), (NAME, "MIT", {"version": "unreleased"}))
        self.assertLessEqual(len(front["description"]), 1024)
        for phrase in ("any United States district court", "Ask which court if unclear.",
                       "General information, not legal advice."):
            self.assertIn(phrase, front["description"])
        self.assertNotIn("-wi", front["name"])

    def test_the_instructions_keep_the_limits(self):
        text = flat((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for phrase in ("unreleased first draft", "which court is the case in?", "Never compute a date",
                       "Do not say which form, if any, fits", "never call a document ready to file",
                       "This project has read the pages of two district courts only",
                       "Do not say that a court accepts or requires a form",
                       "never turn a description of a problem into a form name",
                       "do not carry a Wisconsin statement over to it",
                       "It holds no list of the district courts"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        which = flat((SKILL / "references" / "which-court.md").read_text(encoding="utf-8"))
        self.assertIn("This project has not read that court's own pages", which)
        self.assertIn("Do not say that a court exists, or that it does not.", which)

    def test_adopted_statements_are_reported_and_the_distinct_sources_travel_with_n1(self):
        skill = flat((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        ref = flat((SKILL / "references" / "national-forms.md").read_text(encoding="utf-8"))
        self.assertNotIn("while they are proposals", skill)
        self.assertIn("holds five adopted statements", skill)
        self.assertIn("Add no assurance about any court.", skill)
        self.assertIn("Whenever N1 is used, give N2 and N3 with it", ref)
        self.assertIn("S-14 for N1 and N2 and S-52 for N3", ref)
        self.assertIn("A text-only host can also read the S-14 index pointer", skill)
        self.assertIn("Do not substitute a manual lookup after that failure", skill)
        which = flat((SKILL / "references" / "which-court.md").read_text(encoding="utf-8"))
        self.assertIn("They need no case paper to confirm it", which)

    def test_the_folder_needs_nothing_outside_itself(self):
        for path in skill_tools.skill_files(SKILL):
            if path.suffix == ".py":
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"(?m)^\s*(?:import|from)\s+(?:yaml|requests|federal_sources|skill_tools)\b")
                self.assertNotIn("docs/federal-sources.json", text)
                self.assertNotRegex(text, r"\b(?:urllib|http\.client|socket)\b")
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / NAME
            shutil.copytree(SKILL, copy)
            for args, expected in ((["--national"], "https://www.uscourts.gov/forms-rules/forms"),
                                   (["--form", "JS 44"], "https://www.uscourts.gov/forms-rules/forms/civil-cover-sheet"),
                                   (["--court", "WIWD"], "https://www.wiwd.uscourts.gov/pro-se-forms.html")):
                result = subprocess.run([sys.executable, str(copy / "scripts" / "federal_forms.py"), *args],
                                        capture_output=True, text=True, cwd=folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, result.stdout)

    def test_the_frozen_folder_is_a_different_folder_and_the_court_data_is_its_file(self):
        self.assertTrue((FROZEN / "SKILL.md").is_file())
        self.assertEqual((SKILL / "references" / "courts.json").read_bytes(),
                         (FROZEN / "references" / "courts.json").read_bytes())

    def test_the_clerk_reference_is_the_frozen_file_plus_the_two_registered_addresses(self):
        # The frozen file names each court's document and gives no address, so a reader of that skill
        # alone cannot open the document. This copy adds the address the register holds for each, an
        # instruction to give it, and nothing else. Every other line is the frozen file's.
        rows = {row["id"]: row for row in json.loads(fs.REGISTER.read_text(encoding="utf-8"))["sources"]}
        west, east = rows["S-51"], rows["S-16"]
        self.assertEqual((west["issuer"], west["format"], west["pages"], west["retrieved_at_utc"][:10]),
                         ("W.D. Wis.", "pdf", 4, "2026-11-14"))
        self.assertEqual((east["issuer"], east["format"], east["retrieved_at_utc"][:10]),
                         ("E.D. Wis.", "html", "2026-11-14"))
        self.assertRegex(west["url"], r"^https://www\.wiwd\.uscourts\.gov/[^\s<>#]+\.pdf$")
        self.assertRegex(east["url"], r"^https://www\.wied\.uscourts\.gov/[^\s<>#]+$")
        added = (
            ("  title, this project's record number, the day the record was saved, and that the document\n"
             "  prints no date.\n",
             "- With the source, give the document's address below as a link the person can open. For\n"
             "  the Western District's notice, keep the page number with it. A link to a PDF may open at\n"
             "  its first page.\n"),
            ("four pages, saved 2026-11-14 (UTC). The notice prints no date.\n",
             "\nAddress recorded that day: <%s>.\nThe same file at page 2: <%s#page=2>.\n" % (west["url"], west["url"])),
            ("2026-11-14 (UTC). The page prints no date.\n",
             "\nAddress recorded that day: <%s>.\n" % east["url"]),
        )
        expected = (FROZEN / "references" / "clerks-office.md").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        for after, lines in added:
            self.assertEqual(expected.count(after), 1, after)
            expected = expected.replace(after, after + lines)
        self.maxDiff = None
        mine = (SKILL / "references" / "clerks-office.md").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        self.assertEqual(mine, expected)
        western = mine.split("\n## Western District of Wisconsin\n", 1)[1].split("\n## ", 1)[0]
        eastern = mine.split("\n## Eastern District of Wisconsin\n", 1)[1]
        self.assertEqual((western.count("https://"), eastern.count("https://")), (2, 1))
        self.assertIn("(Page 2.)", western)


class DataAgainstTheRegister(unittest.TestCase):
    def setUp(self):
        self.rows = {row["id"]: row for row in json.loads(fs.REGISTER.read_text(encoding="utf-8"))["sources"]}
        self.data = json.loads((SKILL / "references" / "national-forms.json").read_text(encoding="utf-8"))

    def same_page(self, page, row):
        self.assertEqual((page["title"], page["url"]), (row["title"], row["url"]))
        self.assertEqual(page["fetched_utc"], row["retrieved_at_utc"][:10])
        self.assertEqual(page["date_printed"], row["date_printed"])
        self.assertEqual((row["issuer"], row["title_source"], row["format"]), ("U.S. Courts", "face", "html"))

    def test_the_index_is_the_registers_record_of_the_national_forms_page(self):
        index = self.data["index"]
        self.assertEqual(index["source_id"], "S-14")
        self.same_page(index, self.rows["S-14"])
        self.assertIsNone(index["date_printed"])
        self.assertEqual(self.rows["S-14"]["read_extent"], "part")
        self.assertIn("opening paragraph", self.rows["S-14"]["note"])
        self.assertEqual(set(self.data), {"schema_version", "note", "index", "forms"})

    def test_every_form_page_value_is_the_registers(self):
        forms = self.data["forms"]
        self.assertEqual([form["source_id"] for form in forms], FORM_IDS)
        for form in forms:
            with self.subTest(form=form["source_id"]):
                row = self.rows[form["source_id"]]
                self.same_page(form, row)
                self.assertEqual(row["date_kind"], "effective")
                self.assertIn("title, form number", row["recheck_trigger"])
                self.assertIn("printed date", row["recheck_trigger"])
                if row["id"] == "S-52":
                    self.assertIn("About These Forms", row["recheck_trigger"])
                self.assertTrue(form["date_printed"].startswith("Effective on "))
                recorded = re.match(r"Form page for ([A-Za-z0-9 ]+)\.", row["note"])
                self.assertIsNotNone(recorded)
                self.assertEqual(form["form_number"], recorded.group(1))
                self.assertTrue(form["url"].startswith("https://www.uscourts.gov/forms-rules/forms/"))

    def test_no_title_or_number_is_listed_twice(self):
        seen = set()
        for form in self.data["forms"]:
            for value in (form["title"], form["form_number"]):
                key = flat(value).casefold()
                self.assertNotIn(key, seen)
                seen.add(key)
        self.assertEqual(len(seen), 56)

    def test_the_readme_does_not_overstate_what_was_read(self):
        readme = flat((SKILL / "README.md").read_text(encoding="utf-8"))
        self.assertIn("%d national form pages" % len(self.data["forms"]), readme)
        self.assertIn("the only districts whose own pages this project has read", readme)
        self.assertIn("The maintainer's merge of PR 39 enables the five.", readme)


class LookupTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.data = json.loads((SKILL / "references" / "national-forms.json").read_text(encoding="utf-8"))
        cls.courts = json.loads((SKILL / "references" / "courts.json").read_text(encoding="utf-8"))["courts"]

    def test_the_national_page_is_one_fixed_pointer(self):
        status, out, err = run(self.tool, "--national")
        self.assertEqual((status, err), (0, ""))
        for value in ("Page title: Forms", "Address: https://www.uscourts.gov/forms-rules/forms", "Source: S-14",
                      "Record saved: 2026-11-14 (UTC)", "none; the page prints no date of its own",
                      "It does not say which form, if any, fits a case."):
            self.assertIn(value, out)
        self.assertEqual(len(re.findall(r"https://", out)), 1)

    def test_each_title_and_each_number_returns_its_own_page(self):
        for form in self.data["forms"]:
            for name in (form["title"], form["form_number"], "  " + form["title"].upper() + " ",
                         form["form_number"].lower()):
                with self.subTest(name=name):
                    status, out, err = run(self.tool, "--form", name)
                    self.assertEqual((status, err), (0, ""))
                    self.assertIn("Form number: %s\n" % form["form_number"], out)
                    self.assertIn("Address: %s\n" % form["url"], out)
                    self.assertIn("Source: %s," % form["source_id"], out)
                    self.assertIn("Date printed on the page: %s\n" % form["date_printed"], out)
                    self.assertEqual(len(re.findall(r"https://", out)), 1)

    def test_each_accepted_court_spelling_returns_that_courts_page(self):
        for court in self.courts:
            for name in court["accepted_names"]:
                with self.subTest(name=name):
                    status, out, err = run(self.tool, "--court", name.lower())
                    self.assertEqual((status, err), (0, ""))
                    self.assertIn("Court: %s\n" % court["name"], out)
                    self.assertIn("Address: %s\n" % court["forms_page"]["url"], out)

    def test_json_output_carries_the_same_pointers(self):
        status, out, _ = run(self.tool, "--form", "Pro Se 1", "--json")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out), {"national_form_page": self.data["forms"][0], "checked_today": False})
        status, out, _ = run(self.tool, "--national", "--json")
        self.assertEqual(json.loads(out), {"national_forms_page": self.data["index"], "checked_today": False})
        status, out, _ = run(self.tool, "--court", "E.D. Wis.", "--json")
        self.assertEqual(json.loads(out)["forms_page"], self.courts[0]["forms_page"])

    def test_everything_else_is_refused_and_no_address_is_printed(self):
        refused = [("--court", "Northern District of Illinois"), ("--court", "Milwaukee"), ("--court", "Wisconsin"),
                   ("--court", ""), ("--court", "federal court"), ("--form", "complaint"),
                   ("--form", "the form for suing my landlord"), ("--form", "AO 999"), ("--form", ""),
                   ("--form", "Pro Se"), ("--form", "Complaint for a Civil Case Alleging")]
        for args in refused:
            with self.subTest(args=args):
                status, out, err = run(self.tool, *args)
                self.assertEqual((status, out), (2, ""))
                self.assertNotIn("https://", err)
                self.assertTrue(err.startswith("federal_forms: "))
        _, _, err = run(self.tool, "--court", "Northern District of Illinois")
        self.assertIn("this project has read", flat(err))
        self.assertIn("--national", err)

    def test_standalone_references_accept_portable_newlines(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / NAME
            shutil.copytree(SKILL, copy)
            for name in ("courts.json", "national-forms.json"):
                path = copy / "references" / name
                content = path.read_bytes().replace(b"\r\n", b"\n")
                self.assertIn(b"\n", content)
                path.write_bytes(content.replace(b"\n", b"\r\n"))
                self.assertIn(b"\r\n", path.read_bytes())
            result = subprocess.run([sys.executable, str(copy / "scripts" / "federal_forms.py"), "--national"],
                                    capture_output=True, text=True, cwd=folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Source: S-14", result.stdout)

    def test_typography_from_the_saved_page_and_unrecorded_near_misses(self):
        title = self.data["forms"][1]["title"]
        status, out, _ = run(self.tool, "--form", title.replace("'", "\u2019"))
        self.assertEqual(status, 0)
        self.assertIn(self.data["forms"][1]["url"], out)
        for args in (("--form", "J\u017f 44"), ("--nat",), ("--for", "JS 44"),
                     ("--national", "--national"), ("--national", "https://example.invalid/extra")):
            with self.subTest(args=args):
                status, out, err = run(self.tool, *args)
                self.assertEqual((status, out), (2, ""))
                self.assertNotIn("https://", err)

    def test_bad_usage_is_an_error_with_no_pointer(self):
        for args in ((), ("--form", "JS 44", "--form", "AO 440"), ("--court", "WIED", "--court", "WIWD"),
                     ("--national", "--form", "JS 44"), ("--list-forms", "--json"), ("--list-courts", "--json"),
                     ("--form",), ("JS 44",)):
            with self.subTest(args=args):
                status, out, err = run(self.tool, *args)
                self.assertEqual((status, out), (2, ""))
                self.assertNotIn("https://", err)

    def test_the_lists_name_what_is_held_and_recommend_nothing(self):
        status, out, _ = run(self.tool, "--list-forms")
        self.assertEqual(status, 0)
        rows = [line for line in out.splitlines() if " | " in line]
        self.assertIn("who uses it or whether to file it", out)
        self.assertEqual(rows, ["%s | %s | %s" % (form["form_number"], form["title"], form["source_id"])
                                for form in self.data["forms"]])
        self.assertIn("does not say which form, if any, fits a case", out)
        self.assertIn("The list is not every form the courts publish", out)
        self.assertNotIn("https://", out)
        status, out, _ = run(self.tool, "--list-courts")
        self.assertEqual(status, 0)
        self.assertEqual([line for line in out.splitlines() if not line.startswith(" ")],
                         [court["name"] for court in self.courts])

    def test_a_broken_or_altered_data_file_stops_before_any_output(self):
        good_forms, good_courts = self.tool.FORMS.read_text(encoding="utf-8"), self.tool.COURTS.read_text(encoding="utf-8")

        def changed(text, edit):
            data = json.loads(text)
            edit(data)
            return json.dumps(data)

        def edit_form(key, value):
            return lambda data: data["forms"][3].__setitem__(key, value)

        cases = [
            ("forms", "not json"),
            ("forms", good_forms + " "),
            ("forms", changed(good_forms, lambda data: data["forms"].pop())),
            ("forms", changed(good_forms, lambda data: data["forms"][0].update(url=data["forms"][1]["url"]))),
            ("courts", changed(good_courts, lambda data: data["courts"][0]["accepted_names"].append("Invented City"))),
            ("forms", changed(good_forms, lambda data: data.__setitem__("schema_version", 2))),
            ("forms", changed(good_forms, edit_form("url", "https://example.org/forms"))),
            ("forms", changed(good_forms, edit_form("url", "https://www.uscourts.gov.example.org/x"))),
            ("forms", changed(good_forms, edit_form("source_id", "S-52"))),
            ("forms", changed(good_forms, edit_form("form_number", "Pro Se 1"))),
            ("forms", changed(good_forms, edit_form("fetched_utc", "2026-13-01"))),
            ("forms", changed(good_forms, edit_form("date_printed", None))),
            ("forms", changed(good_forms, edit_form("extra", "value"))),
            ("forms", changed(good_forms, lambda data: data["index"].__setitem__("url", "http://www.uscourts.gov/forms"))),
            ("forms", changed(good_forms, lambda data: data.__setitem__("forms", []))),
            ("courts", changed(good_courts, lambda data: data["courts"].pop())),
            ("courts", changed(good_courts, lambda data: data["courts"][0]["forms_page"].__setitem__(
                "url", "https://www.wiwd.uscourts.gov/pro-se-forms.html"))),
            ("courts", changed(good_courts, lambda data: data["courts"][1]["accepted_names"].append("WIED"))),
        ]
        with tempfile.TemporaryDirectory() as folder:
            for index, (which, text) in enumerate(cases):
                with self.subTest(case=index, file=which):
                    path = Path(folder) / ("%s-%d.json" % (which, index))
                    path.write_text(text, encoding="utf-8")
                    target = "FORMS" if which == "forms" else "COURTS"
                    with patch.object(self.tool, target, path):
                        for args in (("--national",), ("--form", "JS 44"), ("--court", "WIED"), ("--list-forms",),
                                     ("--list-courts",), ("--national", "--json")):
                            status, out, err = run(self.tool, *args)
                            self.assertEqual((status, out), (1, ""))
                            self.assertIn("data problem", err)
            with patch.object(self.tool, "FORMS", Path(folder) / "missing.json"):
                self.assertEqual(run(self.tool, "--national")[:2], (1, ""))


class AdoptedNationalStatements(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "docs" / "adopted-national-statements.json").read_text(encoding="utf-8"))
        self.statements = {item["id"]: item for item in self.record["statements"]}
        self.rows = {row["id"]: row for row in json.loads(fs.REGISTER.read_text(encoding="utf-8"))["sources"]}
        self.reference = (SKILL / "references" / "national-forms.md").read_text(encoding="utf-8")

    def test_adoption_fields_depend_on_the_maintainers_merge(self):
        self.assertIn("take effect only on that merge", self.record["note"])

    def test_the_record_holds_exactly_the_five_national_statements_in_the_adopted_words(self):
        self.assertEqual(list(self.statements), list(ADOPTED))
        self.assertEqual([item["id"] for item in self.record["statements"]], list(ADOPTED))
        self.assertEqual(set(self.record), {"schema_version", "note", "statements"})
        self.assertIs(type(self.record["schema_version"]), int)
        self.assertEqual(self.record["schema_version"], 1)
        frozen = json.loads((ROOT / "docs" / "adopted-statements.json").read_text(encoding="utf-8"))["statements"]
        self.assertEqual([item["id"] for item in frozen], ["W1", "W2", "W3", "W4", "W5", "E1"],
                         "the frozen skill's record holds its six statements and nothing else")
        for key, wording in ADOPTED.items():
            with self.subTest(statement=key):
                item = self.statements[key]
                self.assertEqual(item["text"], wording)
                self.assertEqual((item["adopted_by"], item["adopted_on"], item["attorney_reviewed"]),
                                 ("maintainer", ADOPTED_ON, False))
                expected_decision = {
                    "N1": ("Adopted as proposed for general source questions only. Give N1 with N2 and N3 in "
                           "the same reply. Omit N1 on individual choice, acceptance, requirement or sufficiency questions."),
                    "N2": 'Adopted as proposed. The statement writes "its own" where the page writes "their own".',
                }.get(key, "Adopted as proposed, attributed to the page for the Complaint for a Civil Case and to no other page.")
                self.assertEqual(item["decision"], expected_decision)
                self.assertIsNone(item["court"])
                self.assertEqual(item["audience"],
                                 "People representing themselves in civil cases in any United States district court")

    def test_each_statement_is_tied_to_its_source_record_hash_and_reviewed_passages(self):
        for key, item in self.statements.items():
            with self.subTest(statement=key):
                row = self.rows[item["source_id"]]
                self.assertEqual(item["source_id"], SOURCE_OF[key])
                self.assertEqual(row["issuer"], "U.S. Courts")
                self.assertEqual(item["source_sha256"], row["sha256"], "the source record changed; read the passage again")
                self.assertEqual((item["source_title"], item["source_saved_utc"], item["source_date_printed"]),
                                 (row["title"], row["retrieved_at_utc"][:10], row["date_printed"]))
                self.assertEqual(item["locator"], {
                    "N1": "Opening paragraph, second sentence",
                    "N2": "Opening paragraph, third and fourth sentences",
                    "N3": "About These Forms, Variations Possible, first sentence",
                    "N4": "About These Forms, Not Legal Advice, first sentence, and No Guarantee",
                    "N5": "About These Forms, No Guidance on Timing or Parties, first sentence",
                }[key])
                digest = hashlib.sha256("\n".join(item["supporting_passages"]).encode("utf-8")).hexdigest()
                self.assertEqual(digest, REVIEWED_SUPPORT[key])

    def test_a_source_read_in_part_carries_a_complete_later_reading(self):
        # The six clerk statements require a source the register records as read in full. That check is not
        # relaxed here: a national statement needs either such a source or a recorded complete later reading.
        for key, item in self.statements.items():
            with self.subTest(statement=key):
                row = self.rows[item["source_id"]]
                if row["read_extent"] == "full":
                    self.assertNotIn("complete_reading", item)
                    continue
                self.assertEqual(row["read_extent"], "part")
                reading = item["complete_reading"]
                self.assertEqual(set(reading), {"reader", "read_on", "scope", "sha256"})
                self.assertEqual(reading["sha256"], row["sha256"])
                self.assertEqual(reading["read_on"], READ_ON)
                self.assertEqual(reading["reader"], "PR 39 authoring model (reported reading); no maintainer reading recorded")
                self.assertEqual(reading["scope"], (
                    "Complete text extraction from the saved HTML body with link targets, including navigation, "
                    "the opening paragraph, search controls, all 306 form rows and the footer. The extraction "
                    "excluded scripts, styles, noscript, comments, inline graphics and attributes other than link "
                    "targets. No browser rendering."))
                self.assertIn("reported reading the complete text extraction with link targets on %s" % READ_ON, row["note"])
        self.assertEqual({key for key, item in self.statements.items() if "complete_reading" in item}, {"N1", "N2"})
        self.assertEqual(self.rows["S-52"]["read_extent"], "full")

    def test_n1_is_given_only_with_its_two_companions(self):
        self.assertEqual(self.statements["N1"]["give_with"], ["N2", "N3"])
        for key in ("N2", "N3", "N4", "N5"):
            self.assertNotIn("give_with", self.statements[key])
        self.assertIn("Whenever N1 is used, give N2 and N3 with it", flat(self.reference))
        skill = flat((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Never give N1 without N2 and N3.", skill)
        for instructions in (skill, flat(self.reference)):
            for rule in (
                "Withhold them in a copy from the open PR.",
                "Local installation information must identify the merged edition or its successor.",
                "If provenance is unknown, give national forms pointers only when requested. No live check is needed.",
                "If both companions and their sources will not fit in the same reply, omit N1.",
                "For a request to choose a form, decline the choice. Give no statement as a recommendation.",
                "For a personal question about use, acceptance, requirement or sufficiency, decline to decide.",
                "Omit N1. If helpful, give only N2 and N3 as general background, with their separate sources.",
                "For a mixed request, omit N1 throughout the reply. Address any separately requested general information within that limit.",
            ):
                self.assertIn(rule, instructions)
        self.assertIn("If asked whether this form is enough for this person or court, follow the personal question rule", skill)
        self.assertIn("A general question about what following a form guarantees may receive N4.", skill)

    def test_each_statement_appears_once_in_the_reference_under_its_own_source(self):
        text = self.reference
        self.assertNotIn("proposal", text)
        self.assertIn("merge of PR 39 enables these five statements", flat(text))
        first, second = text.index("## The national forms page"), text.index("## The page for the general civil complaint form")
        self.assertLess(first, second)
        sections = {"S-14": flat(text[first:second]), "S-52": flat(text[second:])}
        for key, wording in ADOPTED.items():
            with self.subTest(statement=key):
                line = "**%s.** %s" % (key, wording)
                self.assertEqual(flat(text).count(line), 1)
                self.assertIn(line, sections[SOURCE_OF[key]])
        self.assertEqual(sorted(set(re.findall(r"\*\*(N\d+)\.\*\*", text))), sorted(ADOPTED))
        for source, section in sections.items():
            row = self.rows[source]
            self.assertIn("project record %s" % source, section)
            self.assertIn("saved %s (UTC)" % row["retrieved_at_utc"][:10], section)
            self.assertIn("<%s>" % row["url"], section)
        self.assertIn("prints no date for the page as a whole", sections["S-14"])
        self.assertIn('prints "Effective on December 1, 2016"', sections["S-52"])
        self.assertIn("form number Pro Se 1", flat(text))

    def test_the_reference_gives_no_address_for_the_court_finder(self):
        addresses = set(re.findall(r"https://[^\s>)]+", self.reference))
        self.assertEqual(addresses, {self.rows["S-14"]["url"], self.rows["S-52"]["url"]})
        self.assertIn("This project has no separate source record for the Finder destination.", flat(self.reference))
        self.assertIn("Do not give an address for it", flat(self.reference))


if __name__ == "__main__":
    unittest.main()
