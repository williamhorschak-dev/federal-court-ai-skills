"""The national skill's court instructions stay word for word as reviewed.

tests/test_national_page_without_court.py checks that the instructions contain the phrases the no-court
exception depends on. A phrase check passes when a sentence is added that contradicts the rule, and it
does not see a sentence it never names. These tests close that gap: the seven items of the section
"Check the court and the request" are held whole, and the instructions and the court file are pinned by
digest. A pin moves only in a change that says what moved it. The manifest alone would not hold a
sentence in place, because the manifest tool rewrites it.

Nothing here runs a host: a match shows what the instructions say, not what a host does with them.
"""
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "federal-civil-filings"
PINS = {
    "SKILL.md": "41f364208d81f064f941f26d806b3a6770e87f4cde92f4ede2d044a63033853b",
    "references/which-court.md": "8541474f84bd93e79bb409a860fe6d7697f7a467a1d1b0b6a7037f85d644bd2f",
}
OPENING = "Read [which-court.md](references/which-court.md) before giving a pointer."
ITEMS = [
    "Use the court the person identifies for this request. For an unrecorded district, follow the confirmation "
    "instructions in which-court.md. Ask if the name or type they give is uncertain, their statements about the "
    "current court conflict, or they describe a removal, transfer or remand without identifying the current "
    "court. Give no pointer or status while resolving that uncertainty.",
    "If the case is in a state court, in a court of appeals or in a bankruptcy court, or it is a criminal case, "
    "say that this skill does not cover it and stop. Draft nothing for it, and do not name a website, an office "
    "or any other place to look for that court: this draft has no reviewed pointer for it.",
    "A person in custody may ask for the same general forms page as any other reader. For help with a prisoner "
    "filing, decline that task and stop. Do not choose a form.",
    "With no court named and none of the stops above, give the federal courts' national forms page when the "
    "person asks for that index, or the page of a national form they ask to locate by exact title or number. "
    "Someone who has not filed can ask for either. Give the requested link first, label it as a U.S. Courts "
    "national page and give its source as described below. Say briefly that no court was identified. Give no "
    "catalog or national statements under this exception. If the form has no exact match in the saved catalog, "
    "say so. Invite the person to check the title or number. Do not substitute a likely form or an unrequested "
    "page.",
    "If they also ask for a local page or other covered court-specific information, give the national pointer "
    "they separately requested and ask which court for the local part. If they also ask whether that form fits "
    "or would be accepted, decline to decide. Naming a form in a question about using it does not by itself ask "
    "for its link.",
    "Otherwise, when the person has not identified the court, ask one short question: which court is the case "
    "in? This includes a local forms request, a general request for forms for their case, and a request solely "
    "for an inventory of forms. Give no page or status on a question-only turn. Decline to choose a form.",
    "Do not work out the court from a city, a county, a state, a case number, a cited rule or statute, or the "
    "name of a case they quote. These clues neither establish a court nor prevent a national page lookup under "
    "the exception.",
]
CLOSING = [
    "Keep the court and the task apart. Naming a district court does not mean the task is covered. A federal "
    "citation in a brief does not make the court federal.",
    "This skill does not check that a court name is a real district court. It holds no list of the district "
    "courts. Attribute an unverified court name to the person.",
]


def flat(text):
    return " ".join(text.split())


def gate():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    marker = "\n## Check the court and the request\n"
    if text.count(marker) != 1:
        raise AssertionError("expected exactly one section named Check the court and the request")
    return text.split(marker, 1)[1].split("\n## ", 1)[0]


class TheCourtInstructionsAreTheReviewedWords(unittest.TestCase):
    def test_the_section_holds_these_seven_items_and_nothing_else(self):
        opening, rest = gate().split("\n- ", 1)
        parts = ("- " + rest).split("\n\n")
        items = [flat(item) for item in parts[0][2:].split("\n- ")]
        self.assertEqual(flat(opening), OPENING)
        self.assertEqual(items, ITEMS)
        self.assertEqual([flat(part) for part in parts[1:] if part.strip()], CLOSING)

    def test_the_instructions_and_the_court_file_are_the_reviewed_files(self):
        for name, pin in PINS.items():
            with self.subTest(file=name):
                digest = hashlib.sha256((SKILL / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                self.assertEqual(digest, pin)


if __name__ == "__main__":
    unittest.main()
