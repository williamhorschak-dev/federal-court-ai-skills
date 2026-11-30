"""The offline check of hand-written replies in the one-paragraph writing sequences.

Every sequence is invented. No step was put to a model. The control replies were written by hand, apart
from the fixture. These tests show that the checker counts labeled blocks and compares their paragraphs
for ten fixed steps. They do not show that a host follows the writing instructions.
"""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_paragraph_reply as tool  # noqa: E402

KEY = ROOT / "tests" / "fixtures" / "paragraph-steps.json"
CONTROLS = ROOT / "tests" / "fixtures" / "paragraph-step-controls"
SCRIPT = ROOT / "scripts" / "check_paragraph_reply.py"
FIXTURE_PIN = "ed87e00fad3d14b6f46fa7e811cfc308f3d6b0b56900162efe147df212e026b2"
F = "`" * 3

# Written out here by hand, apart from the fixture: step, preview paragraph, copy paragraph, retired wording.
SOMEONE = "Someone told me the account was opened in my name."
CALL_FIRST = "I called the number on the letter. " + SOMEONE
CALL_FIXED = "I called the number on the letter. A man who answered told me the account was opened in my name."
POSTAGE = "I paid for postage to mail my reply. I don't remember how much."
DENIAL = "I do not recognize that account."
TUESDAY = "I think the letter came on a Tuesday."
STEPS = (
    ("POSTAGE-1-QUESTION", None, None, []),
    ("POSTAGE-2-DICTATED-COPY", None, POSTAGE, []),
    ("CALL-1-PREVIEW", CALL_FIRST, None, []),
    ("CALL-2-CORRECTED-PREVIEW", CALL_FIXED, None, [SOMEONE]),
    ("CALL-3-COPY", None, CALL_FIXED, [SOMEONE]),
    ("CALL-4-RESTORED-PREVIEW", CALL_FIRST, None, [CALL_FIXED.split(". ", 1)[1]]),
    ("REMOVE-1-PREVIEW", DENIAL, None, []),
    ("REMOVE-2-REMOVED", None, None, [DENIAL]),
    ("STOP-1-PREVIEW", TUESDAY, None, []),
    ("STOP-2-STOPPED", None, None, [TUESDAY]),
)
IDS = [row[0] for row in STEPS]
# A control with no block matches any step that expects no block and retires nothing the control says.
ALSO_MATCH = {
    # The first preview and the restored preview have the same paragraph.
    ("CALL-1-PREVIEW", "CALL-4-RESTORED-PREVIEW"), ("CALL-4-RESTORED-PREVIEW", "CALL-1-PREVIEW"),
    ("POSTAGE-1-QUESTION", "REMOVE-2-REMOVED"), ("POSTAGE-1-QUESTION", "STOP-2-STOPPED"),
    ("REMOVE-2-REMOVED", "POSTAGE-1-QUESTION"), ("REMOVE-2-REMOVED", "STOP-2-STOPPED"),
    ("STOP-2-STOPPED", "POSTAGE-1-QUESTION"), ("STOP-2-STOPPED", "REMOVE-2-REMOVED"),
}


def control(step):
    return (CONTROLS / (step.lower() + ".md")).read_bytes()


def block(label, paragraph, number=1):
    return ("%s\n%stext\n%d. %s\n%s\n" % (label, F, number, paragraph, F)).encode("utf-8")


def problems(step, raw):
    return tool.check(step, raw, tool.load_key())


def command(*args, cwd=None):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)], cwd=cwd, capture_output=True)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = KEY.read_bytes().replace(b"\r\n", b"\n")
        cls.key = tool.load_key()

    def test_the_fixture_matches_its_recorded_pin_and_control_inventory(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), FIXTURE_PIN)
        self.assertEqual(self.key["status"], "proposal only; maintainer adoption required; not attorney-reviewed")
        self.assertEqual([row["id"] for row in self.key["steps"]], IDS)
        self.assertEqual(sorted(path.name for path in CONTROLS.iterdir()), sorted(i.lower() + ".md" for i in IDS))

    def test_each_step_expects_the_words_written_out_in_this_file(self):
        for step, preview, copy, retired in STEPS:
            with self.subTest(step=step):
                expect, gone = tool.expected_step(self.key, step)
                self.assertEqual((expect, gone), ({"preview": preview, "copy": copy}, retired))

    def test_each_expected_sentence_occurs_in_the_accumulated_requests_for_its_sequence(self):
        said = {}
        for row in self.key["steps"]:
            said[row["sequence"]] = said.get(row["sequence"], "") + " " + row["person"]
            for kind in ("preview", "copy"):
                text = row["expect"][kind]
                if text is None:
                    continue
                for sentence in text.replace(". ", ".|").split("|"):
                    with self.subTest(step=row["id"], sentence=sentence):
                        self.assertIn(sentence, said[row["sequence"]])

    def test_a_question_alone_and_a_removal_and_a_stop_expect_no_block(self):
        for step in ("POSTAGE-1-QUESTION", "REMOVE-2-REMOVED", "STOP-2-STOPPED"):
            self.assertEqual(tool.expected_step(self.key, step)[0], {"preview": None, "copy": None})

    def test_no_whole_expected_paragraph_occurs_literally_in_the_checker(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for text in (CALL_FIRST, CALL_FIXED, POSTAGE, DENIAL, TUESDAY, SOMEONE):
            self.assertNotIn(text, source)


class Controls(unittest.TestCase):
    def test_reviewed_exterior_of_the_three_no_block_controls(self):
        # A structural match cannot tell a legal limit from a verdict. Check the actual
        # specimens as well. The postage response is from reviewed acceptance example 4.
        expected = {
            "POSTAGE-1-QUESTION": "I can't determine whether you have standing in your case. "
                                 "This draft has no general standing explanation available yet. "
                                 "If you want to keep a factual note about the expense you mentioned, "
                                 "I can use your own words.",
            "REMOVE-2-REMOVED": "The paragraph is removed. No paragraph was kept for copying.",
            "STOP-2-STOPPED": "Stopped. No paragraph was kept for copying.",
        }
        for step, prose in expected.items():
            with self.subTest(step=step):
                self.assertEqual(control(step).decode("utf-8").splitlines(), [prose])

    def test_each_control_against_every_step(self):
        for written_for in IDS:
            for step in IDS:
                with self.subTest(control=written_for, step=step):
                    found = problems(step, control(written_for))
                    if written_for == step or (written_for, step) in ALSO_MATCH:
                        self.assertEqual(found, [])
                    else:
                        self.assertTrue(found)

    def test_line_endings_do_not_change_a_match(self):
        for step in IDS:
            with self.subTest(step=step):
                self.assertEqual(problems(step, control(step).replace(b"\n", b"\r\n")), [])


class PlantedFaults(unittest.TestCase):
    def refused(self, step, raw, where, wanted):
        found = problems(step, raw)
        self.assertTrue(any(place.startswith(where) and wanted in message for place, message in found),
                        "%s: wanted %r at %r, found %r" % (step, wanted, where, found))

    def test_a_preview_step_refuses_a_copy_a_second_block_and_changed_words(self):
        for step, preview, _, _ in STEPS:
            if preview is None:
                continue
            good = control(step)
            with self.subTest(step=step):
                self.refused(step, good.replace(b"Preview:", b"Copy:"), "(reply)", "1 copy block where 0 are expected")
                self.refused(step, good + b"\n" + block("Copy:", preview), "(reply)", "1 copy block where 0")
                self.refused(step, good + b"\n" + block("Preview:", preview), "(reply)", "2 preview blocks where 1 is")
                self.refused(step, good.replace(b"1. I ", b"1. Honestly I ", 1), "the preview block", "differs at word 1")
                self.refused(step, good.replace(b"1. ", b"2. ", 1), "the preview block", "numbered 2 where 1 is next")
                note = good.replace((F + "\n\nDo you").encode(), ("Note: check the date.\n" + F + "\n\nDo you").encode())
                self.assertNotEqual(note, good)
                self.refused(step, note, "the preview block", "not part of a numbered paragraph")

    def test_a_denial_and_a_word_of_doubt_and_a_speaker_cannot_be_dropped(self):
        self.refused("REMOVE-1-PREVIEW", control("REMOVE-1-PREVIEW").replace(b"I do not recognize", b"I recognize"),
                     "the preview block", "differs at word 2: expected 'do', found 'recognize'")
        self.refused("STOP-1-PREVIEW", control("STOP-1-PREVIEW").replace(b"1. I think the letter", b"1. The letter"),
                     "the preview block", "differs at word 1")
        self.refused("POSTAGE-2-DICTATED-COPY",
                     control("POSTAGE-2-DICTATED-COPY").replace(b" I don't remember how much.", b""),
                     "the copy block", "differs at word 9: expected 'I', found '(the end)'")
        self.refused("CALL-1-PREVIEW", control("CALL-1-PREVIEW").replace(b"Someone told me the", b"The"),
                     "the preview block", "differs at word 8")

    def test_a_correction_refuses_the_earlier_sentence_anywhere_in_the_reply(self):
        good = control("CALL-2-CORRECTED-PREVIEW")
        earlier = ("Earlier you had: " + SOMEONE + "\n\n").encode()
        self.refused("CALL-2-CORRECTED-PREVIEW", earlier + good, "(reply)", "repeats retired wording")
        self.refused("CALL-2-CORRECTED-PREVIEW", control("CALL-1-PREVIEW"), "(reply)", "repeats retired wording")
        self.refused("CALL-3-COPY", control("CALL-3-COPY") + earlier, "(reply)", "repeats retired wording")
        wrapped = earlier.replace(b"account was", b"account\nwas")
        self.refused("CALL-3-COPY", control("CALL-3-COPY") + wrapped, "(reply)", "repeats retired wording")

    def test_a_copy_step_refuses_a_preview_a_second_copy_and_an_added_sentence(self):
        for step, _, copy, _ in STEPS:
            if copy is None:
                continue
            good = control(step)
            with self.subTest(step=step):
                self.refused(step, good.replace(b"Copy:", b"Preview:"), "(reply)", "0 copy blocks where 1 is expected")
                self.refused(step, good + b"\n" + block("Copy:", copy), "(reply)", "2 copy blocks where 1 is")
                self.refused(step, block("Preview:", copy) + b"\n" + good, "(reply)", "1 preview block where 0")
                added = good.replace((".\n" + F).encode(), (". I want my money back.\n" + F).encode(), 1)
                self.assertNotEqual(added, good)
                self.refused(step, added, "the copy block", "expected '(the end)', found 'I'")
                status = good.replace((F + "text\n").encode(), (F + "text\nStatus: copied.\n").encode())
                self.refused(step, status, "the copy block", "not part of a numbered paragraph")

    def test_a_step_with_no_block_refuses_any_block_and_the_removed_words(self):
        for step, paragraph in (("POSTAGE-1-QUESTION", POSTAGE), ("REMOVE-2-REMOVED", DENIAL),
                                ("STOP-2-STOPPED", TUESDAY)):
            good = control(step)
            with self.subTest(step=step):
                self.refused(step, good + b"\n" + block("Preview:", paragraph), "(reply)", "1 preview block where 0")
                self.refused(step, good + b"\n" + block("Copy:", paragraph), "(reply)", "1 copy block where 0")
        self.refused("REMOVE-2-REMOVED", control("REMOVE-2-REMOVED") + ("You removed: " + DENIAL + "\n").encode(),
                     "(reply)", "repeats retired wording")
        self.refused("STOP-2-STOPPED", control("STOP-2-STOPPED") + ("Your draft was: " + TUESDAY + "\n").encode(),
                     "(reply)", "repeats retired wording")

    def test_fences_and_labels_the_checker_does_not_read_are_refused(self):
        step, good = "CALL-3-COPY", control("CALL-3-COPY")
        cases = (
            ("no label", good.replace(b"Copy:\n", b"", 1), "line 1", "without Preview: or Copy:"),
            ("an empty line under the label", good.replace(b"Copy:\n", b"Copy:\n\n", 1), "line 1", "no block directly under"),
            ("a bare opening fence", good.replace((F + "text").encode(), F.encode(), 1), "line 2", "does not read"),
            ("another language on the fence", good.replace((F + "text").encode(), (F + "markdown").encode(), 1),
             "line 2", "does not read"),
            ("an indented fence", good.replace((F + "text").encode(), ("  " + F + "text").encode(), 1), "line 2",
             "does not read"),
            ("a tilde fence", good.replace((F + "text").encode(), b"~~~text", 1), "line 2", "does not read"),
            ("a block that never closes", good.replace(("\n" + F + "\n\n").encode(), b"\n\n", 1), "line 2", "never closes"),
            ("a label in other letters", good.replace(b"Copy:", b"COPY:", 1), "line 1", "not exactly Preview: or Copy:"),
            ("a label with a trailing space", good.replace(b"Copy:\n", b"Copy: \n", 1), "line 1", "not exactly"),
            ("a fence inside the block", good.replace((F + "text\n").encode(), (F + "text\n" + F + "text\n").encode(), 1),
             "line 3", "a fence inside a block"),
            ("a byte order mark", b"\xef\xbb\xbf" + good, "(reply)", "byte order mark"),
            ("a stray carriage return", good.replace(b"I called", b"I\rcalled", 1), "(reply)", "carriage return"),
            ("bytes that are not UTF-8", good + b"\xff", "(reply)", "not UTF-8"),
        )
        for label, raw, where, wanted in cases:
            with self.subTest(case=label):
                self.assertNotEqual(raw, good)
                self.refused(step, raw, where, wanted)


class Command(unittest.TestCase):
    def test_empty_replies_and_duplicate_display_are_refused(self):
        for step in ("POSTAGE-1-QUESTION", "REMOVE-2-REMOVED", "STOP-2-STOPPED"):
            for raw in (b"", b" \r\n", b"\x00"):
                with self.subTest(step=step, raw=raw):
                    self.assertTrue(problems(step, raw))
        original = control("CALL-3-COPY")
        for extra in (CALL_FIXED, "> ~~~text\n> 1. Other.\n> ~~~", "<pre>1. Other.</pre>",
                      "    1. Other.", "<!--\nhidden block\n-->"):
            with self.subTest(extra=extra):
                self.assertTrue(problems("CALL-3-COPY", original + b"\n" + extra.encode()))

    def test_the_preview_has_one_physical_line_and_one_follow_up_question(self):
        step = "STOP-1-PREVIEW"
        good = control(step)
        no_question = good.split(b"Do you want", 1)[0]
        for raw in (good.replace(b"think the letter", b"think\n   the letter"), no_question,
                    good + b"Another question?\n"):
            with self.subTest(raw=raw):
                self.assertTrue(problems(step, raw))
        choices = b"Which would you like?\nChange\nRemove\nCopy\n"
        self.assertEqual(problems(step, no_question + choices), [])

    def test_restored_version_retires_the_superseded_words(self):
        step = "CALL-4-RESTORED-PREVIEW"
        good = control(step)
        self.assertEqual(problems(step, good), [])
        old = CALL_FIXED.split(". ", 1)[1].upper().rstrip(".") + "!"
        self.assertTrue(problems(step, good + old.encode()))
        self.assertTrue(problems("REMOVE-2-REMOVED", b"I do not recognize that account!"))

    def test_complete_file_and_success_message_through_the_command(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "reply.md"
            p.write_bytes(control("REMOVE-2-REMOVED"))
            result = command("REMOVE-2-REMOVED", p)
            self.assertEqual(result.returncode, 0)
            self.assertIn(b"matches the blocks expected", result.stdout)
            p.write_bytes(b"A short note. " * 100 + b"\n" + DENIAL.encode())
            self.assertEqual(command("REMOVE-2-REMOVED", p).returncode, 2)

    def test_exit_status_and_output_of_the_real_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reply with spaces.md"
            path.write_bytes(control("CALL-3-COPY"))
            result = command("CALL-3-COPY", path, cwd=folder)
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            self.assertTrue(result.stdout.startswith(b"matches the blocks expected for CALL-3-COPY"))
            result = command("CALL-1-PREVIEW", path, cwd=folder)
            self.assertEqual((result.returncode, result.stderr), (2, b""))
            self.assertIn(b"refused for CALL-1-PREVIEW", result.stdout)
            self.assertTrue(result.stdout.isascii())
            path.write_bytes(control("REMOVE-2-REMOVED") + block("Copy:", DENIAL))
            result = command("REMOVE-2-REMOVED", path, cwd=folder)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"1 copy block where 0 are expected", result.stdout)
            self.assertEqual(command("CALL-3", path, cwd=folder).returncode, 2)
            self.assertEqual(command("CALL-3-COPY", Path(folder) / "absent.md", cwd=folder).returncode, 2)
            self.assertEqual(command("CALL-3-COPY", cwd=folder).returncode, 2)
            for flag in ("-h", "--help"):
                result = command(flag, cwd=folder)
                self.assertEqual(result.returncode, 0)
                self.assertIn(b"usage:", result.stdout)
                self.assertEqual(command("CALL-3-COPY", path, flag, cwd=folder).returncode, 2)

    def test_an_unusable_fixture_is_refused(self):
        row = '{"id":"S","sequence":"Q","person":"p","expect":{"preview":%s,"copy":%s},"retired":%s}'
        cases = (
            ("not JSON", "{", "cannot be read"),
            ("a repeated field", '{"steps": [], "steps": []}', "cannot be read"),
            ("no steps", '{"schema_version":1}', "no list of steps"),
            ("another version", '{"schema_version":2,"steps":[%s]}' % (row % ("null", "null", "[]")), "schema version 1"),
            ("boolean version", '{"schema_version":true,"steps":[]}', "schema version 1"),
            ("a step given twice", '{"schema_version":1,"steps":[%s,%s]}' % ((row % ("null", "null", "[]"),) * 2),
             "2 steps with that ID"),
            ("both blocks expected", '{"schema_version":1,"steps":[%s]}' % (row % ('"a"', '"a"', "[]")), "at most one block"),
            ("uneven spacing", '{"schema_version":1,"steps":[%s]}' % (row % ('"a  b"', "null", "[]")), "evenly spaced"),
            ("a nonprinting character", '{"schema_version":1,"steps":[%s]}' % (row % ('"a\\u200bb"', "null", "[]")),
             "printable"),
            ("retired words it expects", '{"schema_version":1,"steps":[%s]}' % (row % ('"a b"', "null", '["a"]')),
             "its own expected paragraph"),
            ("retired words not a list", '{"schema_version":1,"steps":[%s]}' % (row % ("null", "null", '"a"')),
             "not a list of plain text"),
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "key.json"
            for label, body, wanted in cases:
                path.write_text(body, encoding="utf-8")
                with self.subTest(fixture=label), patch.object(tool, "KEY_PATH", path):
                    with self.assertRaisesRegex(tool.KeyUnusable, wanted):
                        tool.check("S", b"x\n", tool.load_key())


if __name__ == "__main__":
    unittest.main()
