"""Adopted statements: the record, the register and the skill's reference must agree.

The saved sources are kept outside the repository, so nothing here can check a supporting passage against a
source. These tests tie each statement to the hash of the source it was read from, to the maintainer's adopted
wording, and to the one section of the reference where it may appear.
"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402

SKILL = ROOT / "skills" / "federal-civil-filings-wi"
REFERENCE = SKILL / "references" / "clerks-office.md"
# The maintainer's adopted wording, 2026-11-14.
ADOPTED = {
    "W1": "The Western District's notice directs case-related questions to the case managers in the clerk's office.",
    "W2": "The Western District's notice says you may not contact the judge's chambers directly by telephone, mail or email.",
    "W3": "The Western District's notice says clerk's office staff may help with some questions but are not authorized to give legal advice.",
    "W4": "The notice lists things clerk's office staff may not do:",
    "W5": ("The notice says clerk's office staff may help with court administration and docket management. Its examples "
           "are answering general questions about how the court works, giving general information about court rules, "
           "procedures and practices, and providing or referring you to available court forms."),
    "E1": ("The Eastern District's \"Representing Yourself\" page says the Clerk of Court's staff can help by answering "
           "questions about procedures, but are prohibited from giving legal advice."),
}
W4_ITEMS = [
    "make recommendations or suggest ways to help you win your case",
    "fill out or correct forms for you",
    "predict how or when a judge may decide an issue",
    "interpret a judicial order",
    "calculate response times or certain deadlines",
    "let you speak to a judge outside a court hearing",
    "give you free copies of documents from your case",
    "do legal research for you",
]
SOURCES = {"wiwd": ("S-51", "dfb3d142c45f315ab269ada7b42127b97293074da55c66a1dd9d0ec0d3306c3e", "W.D. Wis."),
           "wied": ("S-16", None, "E.D. Wis.")}


# Verified against the two saved court documents. These identify reviewed source
# passages and locators independently of the mutable survey and statement files.
REVIEWED_SUPPORT = {
    "W1": "1444b33c517fe4b1567a45450827d3a96b369aa0406307c37a7441e0b4f4337e",
    "W2": "94884709070c889ce5ce677ccebd239b44e77dd2fcdbaf7bb1edb4d3357be361",
    "W3": "d277e3000edbca369b7b33a58f270c06b8c9fa24f3a5d2562cc724a6093a6f69",
    "W4": "df7f065e5f97f077eed41f032092e462512eea3f461b3db34cc89629ce218fb4",
    "W5": "36e1f7f8851ba5980e3df1bc73613e983706377f7e44c10d3df3bab6886edfcf",
    "E1": "da38704f290be8f7d331cb503e06a06006ccf7361a2fc7cacec0691cbba3ca44",
}


def flat(text):
    return " ".join(text.split())


class AdoptedStatements(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "docs" / "adopted-statements.json").read_text(encoding="utf-8"))
        self.statements = {item["id"]: item for item in self.record["statements"]}
        self.register = {row["id"]: row for row in json.loads(fs.REGISTER.read_text(encoding="utf-8"))["sources"]}
        text = REFERENCE.read_text(encoding="utf-8")
        west_at, east_at = text.index("## Western District of Wisconsin"), text.index("## Eastern District of Wisconsin")
        self.assertLess(west_at, east_at)
        self.sections = {"wiwd": flat(text[west_at:east_at]), "wied": flat(text[east_at:])}

    def test_the_record_holds_exactly_the_six_adopted_statements_in_the_adopted_words(self):
        self.assertEqual(list(self.statements), ["W1", "W2", "W3", "W4", "W5", "E1"])
        for key, wording in ADOPTED.items():
            with self.subTest(statement=key):
                self.assertEqual(self.statements[key]["text"], wording)
        self.assertEqual(self.statements["W4"]["items"], W4_ITEMS)
        self.assertNotIn("items", self.statements["W5"])

    def test_each_statement_is_tied_to_its_source_record_and_hash(self):
        for key, item in self.statements.items():
            with self.subTest(statement=key):
                source_id, digest, issuer = SOURCES[item["court"]]
                row = self.register[item["source_id"]]
                self.assertEqual((item["source_id"], row["issuer"]), (source_id, issuer))
                self.assertEqual(item["source_sha256"], row["sha256"], "the source record changed; read the passage again")
                if digest:
                    self.assertEqual(row["sha256"], digest)
                self.assertEqual((item["source_title"], item["source_saved_utc"], item["source_date_printed"]),
                                 (row["title"], row["retrieved_at_utc"][:10], row["date_printed"]))
                self.assertEqual(row["read_extent"], "full")
                self.assertTrue(item["locator"].strip() and item["supporting_passages"])
                self.assertEqual((item["adopted_by"], item["adopted_on"], item["attorney_reviewed"]),
                                 ("maintainer", "2026-11-14", False))
        self.assertEqual({item["court"] for key, item in self.statements.items() if key.startswith("W")}, {"wiwd"})
        self.assertEqual(self.statements["E1"]["court"], "wied")

    def test_every_line_in_the_installed_reference_is_accounted_for(self):
        expected = (ROOT / "tests" / "fixtures" / "clerks-office-outline.md").read_text(encoding="utf-8")
        for item in self.record["statements"]:
            marker = "{{" + item["id"] + "}}"
            self.assertEqual(expected.count(marker), 1, item["id"])
            expected = expected.replace(marker, item["text"])
            if "items" in item:
                items = item["items"]
                lines = ["  - " + value + ("." if index == len(items) - 1 else ";")
                         for index, value in enumerate(items)]
                item_marker = "{{" + item["id"] + "_items}}"
                self.assertEqual(expected.count(item_marker), 1)
                expected = expected.replace(item_marker, "\n".join(lines))
        self.assertNotIn("{{", expected)
        self.maxDiff = None
        self.assertEqual(REFERENCE.read_text(encoding="utf-8"), expected)

    def test_scope_is_people_representing_themselves_in_civil_cases_in_one_named_court(self):
        for key, item in self.statements.items():
            with self.subTest(statement=key):
                district = "Western" if item["court"] == "wiwd" else "Eastern"
                self.assertEqual(item["audience"], "People representing themselves in civil cases in the United States "
                                 "District Court for the %s District of Wisconsin" % district)

    def test_source_support_matches_the_passage_review(self):
        for item in self.record["statements"]:
            with self.subTest(statement=item["id"]):
                self.assertIs(type(item["attorney_reviewed"]), bool)
                evidence = [item["source_id"], item["source_sha256"], item["locator"],
                            item["supporting_passages"]]
                encoded = json.dumps(evidence, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                self.assertEqual(hashlib.sha256(encoded).hexdigest(), REVIEWED_SUPPORT[item["id"]],
                                 "source evidence changed; compare the passage with the saved source")

    def test_the_words_certain_deadlines_are_kept(self):
        self.assertIn("calculate response times or certain deadlines", self.statements["W4"]["items"])
        self.assertIn("Calculate response times or certain deadlines.", self.statements["W4"]["supporting_passages"])
        self.assertIn("calculate response times or certain deadlines;", self.sections["wiwd"])

    def test_each_statement_appears_only_in_its_own_courts_section(self):
        for key, item in self.statements.items():
            own, other = (("wiwd", "wied") if item["court"] == "wiwd" else ("wied", "wiwd"))
            with self.subTest(statement=key):
                self.assertIn(item["text"], self.sections[own])
                self.assertNotIn(item["text"], self.sections[other])
                self.assertIn("**%s.**" % key, self.sections[own])
                self.assertNotIn("**%s.**" % key, self.sections[other])
        for entry in W4_ITEMS:
            self.assertIn(entry, self.sections["wiwd"])
            self.assertNotIn(entry, self.sections["wied"])

    def test_each_section_names_its_source_and_says_it_prints_no_date(self):
        self.assertIn("project record S-51", self.sections["wiwd"])
        self.assertIn("The notice prints no date.", self.sections["wiwd"])
        self.assertIn("project record S-16", self.sections["wied"])
        self.assertIn("The page prints no date.", self.sections["wied"])
        self.assertIn("This is the only Eastern District statement adopted.", self.sections["wied"])
        for section in self.sections.values():
            self.assertIn("Not for any other court, and not for criminal cases.", section)

    def test_the_skill_sends_the_assistant_to_the_reference_with_its_limits(self):
        text = flat((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for phrase in ("[clerks-office.md](references/clerks-office.md)",
                       "Use only the section for the court the person named.",
                       "Give the statement that answers the question. Do not recite the whole list.",
                       "Add no advice about what to ask, file or do"):
            self.assertIn(phrase, text)
        reference = flat(REFERENCE.read_text(encoding="utf-8"))
        for phrase in ("None of this is legal advice and none of it is attorney-reviewed.",
                       "Do not carry a statement from one court to the other.",
                       "do not say which"):
            self.assertIn(phrase, reference)


if __name__ == "__main__":
    unittest.main()
