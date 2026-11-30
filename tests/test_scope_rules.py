"""Check the published wording of the scope decision, notices and freeze instruction.

These checks compare the text a contributor reads. User-visible behavior and the contents
of the frozen skill require separate checks.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The four scope blocks are compared together so that an added exception or a
# sentence moved between policy blocks changes the comparison.
EXPECTED_RULES = """\
- **The publisher gives general information and software.** The maintainer never receives,
  reviews or decides anything about a person's case. The public federal complaint skill does not
  assess the legal significance of a person's own facts, directly or indirectly. Do not say what claim fits,
  what allegation would make it stronger, whether the person has standing against someone
  for a particular remedy, or why a court can hear their case. Do not convey the same answer
  by a score, ranking, conditional verdict, matched example, choice of authority or request
  to confirm a legal conclusion. Give no odds. The person chooses their claims, defendants,
  relief, court and whether to file.
- **Where complaint writing help applies.** The public federal complaint skill covers non-prisoner
  civil complaints in the Eastern and Western Districts of Wisconsin. Show the named
  district's form and guide first, or offer both labeled outlines if neither district is
  named. A structure request takes no personal facts or Python. Prisoner, habeas and Social
  Security complaints stay as pointers.
  Teach causes of action, standing and federal subject-matter jurisdiction separately, using
  adopted sources and invented examples independent of the person's account. The person chooses the
  events, parties, section and relief they want to describe. Help arrange their own factual
  words, preserve who said what and their uncertainty, and ask optional neutral questions
  only about an event they chose to include. Allow skipping, correction and removal. Keep
  notes and unanswered questions outside the copyable text. The person controls legal
  sections and may leave them blank in a working draft.
- **Private research.** Keep personalized assessment work private and use invented accounts
  only. Keep that material outside publicly distributed files, including any repository
  made public.
- **What stays out.** Choosing a claim, a defense, a court, a form or a motion for a
  person. Saying whether or when to file, or that a paper is ready to file. Predicting
  what a judge will do. Reading an order to tell a person what it requires of them.
  Supplying a fact the person did not supply. Any contact with the publisher about a
  person's case. In the public federal complaint skill, do not apply a legal test to a
  person's story, suggest allegations for legal effect or invite confirmation of a legal
  conclusion. The person's factual draft includes only what they supply.
"""

EXPECTED_README_SCOPE = """\
On 2026-11-15 the maintainer authorized work on a second skill for preliminary assessment.
On 2026-11-18 he narrowed that plan for the public federal complaint skill. Under that plan, the
skill is to show the named district's complaint form and guide (both districts if none is
named), help a person write selected facts in their own words, and teach causes of action,
standing and federal subject-matter jurisdiction separately using individually adopted
sources and invented examples.

The public federal complaint skill gives no personalized evaluation, directly or indirectly.
The person chooses the parties, claims, placement, relief and whether to file. Personalized
assessment stays private, on invented accounts. This product decision makes no claim of legal
clearance. Attorney review remains optional. This draft includes the two districts' complaint packet maps,
bar referral contacts and writing help for one factual paragraph in the person's own words.
None of the three general explanations has been adopted. See [AGENTS.md](AGENTS.md).
"""


def words(text):
    return " ".join(text.split())


class ScopeRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_four_scope_rules_match_in_order_with_all_qualifications(self):
        start = "Rules that hold for every change:"
        end = "- **The frozen skill does not change.**"
        self.assertEqual(self.rules.count(start), 1)
        self.assertEqual(self.rules.count(end), 1)
        scope = self.rules.split(start, 1)[1].split(end, 1)[0]
        self.assertEqual(words(scope), words(EXPECTED_RULES))

    def test_readme_explains_the_scope_and_status_of_the_planned_skill(self):
        heading = "## Scope of the complaint skill\n"
        self.assertEqual(self.readme.count(heading), 1)
        section = self.readme.split(heading, 1)[1].split("\n## ", 1)[0]
        self.assertEqual(words(section), words(EXPECTED_README_SCOPE))

    def test_the_wider_rule_of_2026_11_15_is_gone(self):
        for text in (words(self.rules), words(self.readme)):
            for phrase in (
                "The software may assess and draft for its user.",
                "may give a preliminary assessment",
                "answer three questions separately",
                "say which causes of action the facts plausibly support",
            ):
                with self.subTest(phrase=phrase):
                    self.assertNotIn(phrase, text)
        self.assertNotIn("General information only.** Nothing here decides anything about a person's case.",
                         words(self.rules))

    def test_attorney_notice_and_freeze_instructions_are_stated(self):
        rules = words(self.rules)
        readme = words(self.readme)
        self.assertIn("Consulting an attorney is not a condition of building or publishing this project", rules)
        self.assertIn("Make no claim of attorney review.", rules)
        self.assertIn("**No deadline calculation.**", rules)
        self.assertIn("He does not review individual matters or give advice on them.", readme)
        self.assertIn("The project makes no claim of attorney review.", readme)
        self.assertIn("`skills/federal-civil-filings-wi` stays general information, byte for byte, "
                      "while routing dataset version 2 is frozen on it.", rules)


if __name__ == "__main__":
    unittest.main()
