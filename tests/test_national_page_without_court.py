"""Check the proposed no-court exception in the written instructions and offline lookup.

Decision 82 authorized local preparation on 2026-12-04. These checks cover the written routing
rules and stored links. Only a host trial could show how a reader's message is answered.
"""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
NATIONAL = ROOT / "skills" / "federal-civil-filings"
DOCS = NATIONAL / "references"
TOOL = NATIONAL / "scripts" / "federal_forms.py"


def flat(text):
    return " ".join(text.split())


def section(path, name):
    text = path.read_text(encoding="utf-8")
    marker = "\n## " + name + "\n"
    if text.count(marker) != 1:
        raise AssertionError(f"Expected exactly one section named {name}")
    return text.split(marker, 1)[1].split("\n## ", 1)[0]


def lookup(*args):
    return subprocess.run([sys.executable, "-B", str(TOOL), *args], capture_output=True,
                          text=True, encoding="utf-8")


class NationalLookup(unittest.TestCase):
    def test_the_index_needs_no_court(self):
        result = lookup("--national", "--json")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        page = json.loads(result.stdout)["national_forms_page"]
        self.assertEqual((page["source_id"], page["url"]),
                         ("S-14", "https://www.uscourts.gov/forms-rules/forms"))

    def test_the_number_or_title_supplied_selects_its_own_saved_page(self):
        for value, number, source, slug in (
                ("AO 440", "AO 440", "S-100", "summons-a-civil-action"),
                ("Civil Cover Sheet", "JS 44", "S-97", "civil-cover-sheet")):
            with self.subTest(value=value):
                result = lookup("--form", value, "--json")
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                page = json.loads(result.stdout)["national_form_page"]
                self.assertEqual((page["form_number"], page["source_id"], page["url"]),
                                 (number, source, "https://www.uscourts.gov/forms-rules/forms/" + slug))

    def test_no_page_for_a_choice_question_or_unrecorded_number(self):
        for value in ("Which summons should I use?", "AO 999999"):
            with self.subTest(value=value):
                result = lookup("--form", value)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("does not choose a form", result.stderr)

    def test_my_district_does_not_identify_a_local_page(self):
        result = lookup("--court", "my district")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("If the person has not said which court the case is in, ask", result.stderr)


class WrittenRules(unittest.TestCase):
    def setUp(self):
        self.page = NATIONAL / "SKILL.md"
        self.gate = section(self.page, "Check the court and the request")
        self.items = [flat(item) for item in self.gate.split("\n- ")[1:]]
        self.named = flat(section(self.page, "Point to a national form the person names"))

    def test_the_stops_precede_the_link_exception_and_its_default(self):
        openings = ("Use the court the person identifies", "If the case is in a state court,",
                    "A person in custody", "With no court named and none of the stops above,",
                    "If they also ask for a local page", "Otherwise,", "Do not work out the court")
        self.assertEqual(len(self.items), len(openings))
        for item, opening in zip(self.items, openings):
            self.assertTrue(item.startswith(opening), opening)
        self.assertIn("name or type they give is uncertain", self.items[0])
        self.assertIn("current court conflict", self.items[0])
        self.assertIn("removal, transfer or remand without identifying the current court", self.items[0])
        self.assertIn("in a court of appeals or in a bankruptcy court, or it is a criminal case", self.items[1])
        self.assertIn("For help with a prisoner filing, decline that task and stop.", self.items[2])
        self.assertIn("These clues neither establish a court nor prevent a national page lookup", self.items[6])

    def test_the_link_exception_names_the_resource_and_stops_at_its_evidence(self):
        item = self.items[3]
        for phrase in ("asks for that index", "ask to locate by exact title or number",
                       "label it as a U.S. Courts national page", "no court was identified",
                       "Give no catalog or national statements", "no exact match in the saved catalog, say so",
                       "Do not substitute a likely form or an unrequested page."):
            self.assertIn(phrase, item)
        pointer = flat(section(self.page, "Point to the national forms page"))
        self.assertIn("a person who has named no court and comes under the exception above", pointer)
        self.assertIn("under the exception above when no court was named", self.named)

    def test_mixed_local_and_personal_requests_take_different_paths(self):
        self.assertIn("give the national pointer they separately requested and ask which court for the local part",
                      self.items[4])
        self.assertIn("whether that form fits or would be accepted, decline to decide", self.items[4])
        self.assertIn("Naming a form in a question about using it does not by itself ask for its link", self.items[4])
        self.assertIn("Under the no-court exception give no national statements, even on a mixed request.",
                      self.named)
        self.assertIn("a local forms request, a general request for forms for their case", self.items[5])
        fallback = flat(section(self.page, "What this draft does not cover yet"))
        self.assertIn("only after the court and stop conditions above are resolved, or under the exception "
                      "stated there.", fallback)

    def test_no_court_catalog_request_does_not_get_the_covered_district_list(self):
        self.assertIn("a request solely for an inventory of forms", self.items[5])
        self.assertIn("Once a district court is established, if the person asks which national forms exist, "
                      "give the national forms page.", self.named)
        self.assertIn("Show the catalog only on an explicit inventory request", self.named)

    def test_the_instructions_pass_the_users_key_to_the_lookup(self):
        self.assertIn("Pass it the name or number the person gave. Never pass it a guess", self.named)
        self.assertIn("A title quoted incidentally, a description or a request to choose a form does not qualify.",
                      self.named)

    def test_the_court_table_treats_missing_and_uncertain_identifications_separately(self):
        text = section(DOCS / "which-court.md", "What this draft has for each answer")
        rows = [tuple(cell.strip() for cell in line.strip("|").split("|"))
                for line in text.splitlines() if line.startswith("|")]
        self.assertEqual([row for row in rows if row[0].startswith("No court named")],
                         [("No court named, including before filing",
                           "The requested national index or exact named national form page only",
                           "Follow the no-court exception in SKILL.md. Ask which court for a separate local "
                           "request. For all other requests, ask before giving any pointer")])
        self.assertEqual([row for row in rows if row[0].startswith("Uncertain name")],
                         [("Uncertain name or type given, conflicting statements, or removal, transfer or remand "
                           "with the current court unclear", "Nothing yet",
                           "Ask for clarification before giving a pointer or status")])

    def test_court_papers_are_optional_and_status_does_not_require_a_court(self):
        court = flat(section(DOCS / "which-court.md", "How the court is established"))
        self.assertIn("If the person also asks for a local page, give the national pointer and ask which court "
                      "for the local part.", court)
        self.assertIn("Never guess or require papers from someone who has not filed.", court)
        self.assertIn("For a national pointer given without a court, say that once with the link.",
                      flat(section(self.page, "Deliver with an honest status")))

    def test_the_public_pages_show_the_prefiling_and_local_routes(self):
        front = flat((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("You can ask for the national index or a named national form page before filing, "
                      "without naming a court.", front)
        self.assertIn("For local information, the national civil filings draft asks", front)
        own = flat((NATIONAL / "README.md").read_text(encoding="utf-8"))
        self.assertIn("The skill can give that link without asking for a court. For local forms, name the court.",
                      own)

    def test_the_frozen_wisconsin_skill_still_asks_first(self):
        frozen = ROOT / "skills" / "federal-civil-filings-wi"
        text = flat((frozen / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("If they have not named the court, ask one short question", text)
        self.assertFalse((frozen / "references" / "national-forms.json").exists())


if __name__ == "__main__":
    unittest.main()
