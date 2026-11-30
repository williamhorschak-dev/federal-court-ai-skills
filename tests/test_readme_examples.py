"""The examples a reader can copy must agree with the reviewed controls and maps."""
from pathlib import Path
import re
import unittest

from scripts.skill_tools import local_target_exists, markdown_targets


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (ROOT / "README.md").read_text(encoding="utf-8").split("## Try the examples\n", 1)[1].split("\n## ", 1)[0]
COPY = "tests/fixtures/complaint-copy-controls/copy-postage-dictated.txt"
OUTLINE = "skills/federal-complaint-wi/references/complaint-outline.md"


class ReadmeExampleTests(unittest.TestCase):
    def test_visible_copy_is_verbatim(self):
        section = EXAMPLES.split("### See exactly what you would copy\n", 1)[1].split("\n### ", 1)[0]
        blocks = re.findall(r"^```text\n(.*?)^```$", section, re.M | re.S)
        self.assertEqual(blocks, [(ROOT / COPY).read_text(encoding="utf-8")])

    def test_both_packet_starts_match_the_map(self):
        districts = r"(Eastern|Western) District of Wisconsin"
        printed = re.findall(districts + r" starts the blank form on \*\*PDF page (\d+)\*\*", EXAMPLES)
        mapped = re.findall(districts + r": blank complaint, PDF p\. (\d+)\]", (ROOT / OUTLINE).read_text(encoding="utf-8"))
        self.assertCountEqual([district for district, page in mapped], ["Eastern", "Western"])
        self.assertCountEqual(printed, mapped)

    def test_links_reach_the_named_examples(self):
        labeled = dict(re.findall(r"\[([^\]\n]+)\]\(([^)\n]+)\)", EXAMPLES))
        controls = "tests/fixtures/paragraph-step-controls/"
        for label, target in {
            "first preview": controls + "call-1-preview.md",
            "corrected preview": controls + "call-2-corrected-preview.md",
            "final copy": controls + "call-3-copy.md",
            "plain-text postage example": COPY,
            "See the two maps and court links": OUTLINE,
            "read the Ohio entry on GitHub": "skills/federal-complaint-wi/references/find-a-lawyer.md#ohio",
        }.items():
            with self.subTest(label=label):
                self.assertEqual(labeled.get(label), target)
        for target in markdown_targets(EXAMPLES):
            with self.subTest(target=target):
                self.assertTrue(local_target_exists(ROOT, ROOT, target))
                if target.endswith("#ohio"):
                    text = (ROOT / target.split("#")[0]).read_text(encoding="utf-8")
                    self.assertRegex(text, r"(?m)^#{1,6} Ohio$")
