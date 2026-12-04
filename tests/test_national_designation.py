"""The public pages must say plainly that no public copy of the national skill is designated.

The national skill gives its five adopted statements only in a copy that local installation information
identifies as the maintainer-merged edition or its successor. The download guide says to use that
designation only when the maintainer identifies the precise public revision or package. No page of this
repository identifies one. Until one does, the front page and the download guide say so, and both send
the reader to the file where the five statements can be read.

If the maintainer later designates a revision, or the skill's condition is removed, these tests fail and
the three passages are rewritten together. Nothing here runs a host: a match shows what the pages say
the instructions call for, not what a host does with a copy.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "federal-civil-filings"
STATEMENTS = "skills/federal-civil-filings/references/national-forms.md"


def flat(path):
    return " ".join(path.read_text(encoding="utf-8").split())


README = flat(ROOT / "README.md")
GUIDE = flat(ROOT / "docs" / "DOWNLOADS.md")


class NoPublicCopyIsDesignated(unittest.TestCase):
    def test_the_skill_still_sets_the_condition_the_pages_describe(self):
        self.assertIn("Local installation information must identify the merged edition or its successor.",
                      flat(SKILL / "SKILL.md"))
        self.assertIn("An unlabelled copy gives only requested national pointers.", flat(SKILL / "README.md"))
        self.assertTrue((ROOT / STATEMENTS).is_file())

    def test_the_front_page_says_so_where_it_first_mentions_the_five_statements(self):
        self.assertNotIn("and includes five adopted source statements.", README)
        self.assertIn("The national draft gives forms pointers. It also holds five adopted source statements, "
                      "which its instructions give only in a copy the maintainer has designated. This repository "
                      "designates no public copy, so those instructions call for forms pointers only in a copy you download. You "
                      "can [read the five statements](%s) yourself." % STATEMENTS, README)

    def test_the_front_page_says_so_where_it_describes_the_national_draft(self):
        self.assertIn("and only in a copy identified locally as the merged edition. This repository designates "
                      "no public copy as that edition, so the instructions in a copy you download call for forms pointers only. "
                      "[Read the five statements and their sources](%s)." % STATEMENTS, README)

    def test_the_download_guide_says_so_and_tells_the_reader_what_to_do(self):
        self.assertNotIn("For other copies leave the designation unset.", GUIDE)
        self.assertIn("Use that designation only when the maintainer identifies the precise public revision or "
                      "package as carrying that edition. The maintainer has identified none: no page of this "
                      "repository designates a public revision or package. Leave the designation unset for any "
                      "copy you get here. The forms lookup still works, and you can read the five statements and "
                      "their sources yourself in [national-forms.md](../%s)." % STATEMENTS, GUIDE)

    def test_only_these_two_pages_speak_of_a_designation(self):
        # A page that designated a copy would have to use the word. Outside the skill folders, the only
        # Markdown files that use it are the two pages held above, which say there is none.
        found = sorted(path.relative_to(ROOT).as_posix()
                       for folder in (ROOT, ROOT / "docs", ROOT / ".github")
                       for path in (folder.glob("*.md") if folder == ROOT else folder.rglob("*.md"))
                       if "designat" in path.read_text(encoding="utf-8").lower())
        self.assertEqual(found, ["README.md", "docs/DOWNLOADS.md"])


if __name__ == "__main__":
    unittest.main()
