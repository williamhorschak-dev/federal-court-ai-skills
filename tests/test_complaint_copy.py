"""Check the exact-copy checker, its reviewed expected texts and its hand-typed controls.

The expected texts in tests/fixtures/complaint-copy-expectations.json were written by hand for two invented
accounts. These tests hold the relations between them (a corrected label reaches both paragraphs that use
it, an earlier reply stays as confirmed, an omitted paragraph and a removed fact leave the rest untouched,
a skipped date stays out, one account borrows nothing from the other), confirm that each control matches
its own target and no other, and confirm that the checker refuses planted faults at the place it names.

A green run shows what the checker accepts and refuses. No account, request or copy here was put to a
model, so it shows nothing about what a host writes, and no test judges whether a wording hints at a legal
answer.
"""
import contextlib
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_complaint_copy as tool  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "complaint-copy-expectations.json"
CONTROLS = ROOT / "tests" / "fixtures" / "complaint-copy-controls"
# A pin moves only in a change that says what moved it and why.
FIXTURE_PIN = "a525546b4d18abcb5ca60f47e8f1816d3b05593c47563dd748d243f3704f470d"
TARGETS = ["COPY-LETTER-FIRST-PREVIEW", "COPY-LETTER-CONFIRMED", "COPY-LETTER-WITHOUT-LAST",
           "COPY-LETTER-CALL-REMOVED", "COPY-POSTAGE-DICTATED"]
# Independently read from the reviewed examples. Hash the UTF-8 paragraphs joined by
# one LF, without numbering or a final LF. See docs/SOURCE-MAINTENANCE.md.
REVIEWED_TEXT_HASHES = {
    "COPY-LETTER-FIRST-PREVIEW": "0fdb3ace9b882feff3281419932d1d2cdb13ba98552be9a06c1d2b5f6cdad76e",
    "COPY-LETTER-CONFIRMED": "7931b1d29e0cb074e87fcdabab80741bbb8c8a7872b0d5666f95715492748d14",
    "COPY-LETTER-WITHOUT-LAST": "421775d89acaa6931245685fee9fc4a6e67865772c97448e3fbee1c525f79e29",
    "COPY-LETTER-CALL-REMOVED": "821170a0db02ae6dce583c3a097bd1595a75ee64d54bb971daa1cee9332d2318",
    "COPY-POSTAGE-DICTATED": "ce4abdbbef2c00cd72258fcedee5c92d874097b6a71d4a6987845a0088e5c00b",
}


def control(target):
    return (CONTROLS / (target.lower() + ".txt")).read_bytes().replace(b"\r\n", b"\n")


def run(target, raw):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "copy.txt"
        path.write_bytes(raw)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = tool.main([target, str(path)])
    return code, out.getvalue()


class ExpectedTexts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = FIXTURE.read_bytes().replace(b"\r\n", b"\n")
        cls.key = json.loads(cls.raw.decode("ascii"))
        cls.targets = {row["id"]: row for row in cls.key["targets"]}
        cls.accounts = {row["id"]: row for row in cls.key["accounts"]}

    def paragraphs(self, target):
        return self.targets[target]["paragraphs"]

    def test_the_fixture_matches_its_recorded_pin_and_control_inventory(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), FIXTURE_PIN)
        self.assertEqual(self.key["status"], "proposal only; maintainer adoption required; not attorney-reviewed")
        self.assertEqual(list(self.targets), TARGETS)
        self.assertEqual(sorted(path.name for path in CONTROLS.iterdir()), sorted(t.lower() + ".txt" for t in TARGETS))

    def test_paragraphs_match_the_independent_acceptance_record(self):
        self.assertEqual(set(self.targets), set(REVIEWED_TEXT_HASHES))
        for target, digest in REVIEWED_TEXT_HASHES.items():
            with self.subTest(target=target):
                text = "\n".join(self.paragraphs(target)).encode("utf-8")
                self.assertEqual(hashlib.sha256(text).hexdigest(), digest)

    def test_each_target_lists_its_accounts_later_word_ids_in_order(self):
        for target, row in self.targets.items():
            account = self.accounts[row["account_id"]]
            later = [item["id"] for item in account["later_words"]]
            with self.subTest(target=target):
                self.assertTrue(row["after"])
                self.assertEqual([item for item in later if item in row["after"]], row["after"],
                                 "the words a target follows are the account's, in the account's order")
                self.assertEqual(tool.expected_paragraphs(self.key, target), row["paragraphs"])

    def test_a_corrected_label_reaches_both_paragraphs_and_the_earlier_reply_stays(self):
        first, confirmed = self.paragraphs("COPY-LETTER-FIRST-PREVIEW"), self.paragraphs("COPY-LETTER-CONFIRMED")
        self.assertEqual((len(first), len(confirmed)), (6, 6))
        changed = [i for i, (a, b) in enumerate(zip(first, confirmed)) if a != b]
        self.assertEqual(changed, [1, 2])
        for i in changed:
            self.assertEqual(first[i].replace("furniture store", "home goods"), confirmed[i])
            self.assertIn("The letter says that", confirmed[i])
        self.assertEqual(first[5], confirmed[5])
        self.assertIn("My reply says that I do not recognize any furniture store account.", confirmed[5])
        correction = next(item["words"] for item in self.accounts["ACCOUNT-LETTER"]["later_words"]
                          if item["id"] == "L-CORRECT-LABEL")
        self.assertIn("home goods account", correction)

    def test_an_omitted_paragraph_and_a_removed_fact_leave_the_rest_untouched(self):
        confirmed = self.paragraphs("COPY-LETTER-CONFIRMED")
        self.assertEqual(self.paragraphs("COPY-LETTER-WITHOUT-LAST"), confirmed[:5])
        removed = self.paragraphs("COPY-LETTER-CALL-REMOVED")
        self.assertEqual(removed, confirmed[:4] + confirmed[5:])
        for word in ("called", "told", "Someone", "number"):
            with self.subTest(word=word):
                self.assertNotIn(word, " ".join(removed))

    def test_letter_attribution_call_wording_and_listed_unselected_phrases(self):
        for target in TARGETS[:2]:
            paragraphs = self.paragraphs(target)
            with self.subTest(target=target):
                self.assertTrue(paragraphs[1].startswith("The letter says that I owe money on a "))
                self.assertTrue(paragraphs[2].startswith("The letter says that the "))
                self.assertEqual(paragraphs[3], "I do not recognize that account.")
                self.assertEqual(paragraphs[4], "I called the number on the letter. Someone told me the account "
                                                "was opened in my name.")
        everything = " ".join(text for row in self.targets.values() for text in row["paragraphs"])
        for added in ("whether that is true", "the person who answered", "because", "past due and"):
            with self.subTest(added=added):
                self.assertNotIn(added, everything)
        self.assertNotIn(" I owe money", everything.replace("The letter says that I owe money", ""))

    def test_no_digit_or_dollar_sign_and_the_preview_records_the_skipped_date(self):
        for target, row in self.targets.items():
            for text in row["paragraphs"]:
                with self.subTest(target=target, text=text[:30]):
                    self.assertIsNone(re.search(r"\d|\$", text))
        self.assertIn("L-SKIP-DATE", self.targets["COPY-LETTER-FIRST-PREVIEW"]["after"])

    def test_the_postage_paragraph_matches_the_entire_dictated_passage(self):
        paragraphs = self.paragraphs("COPY-POSTAGE-DICTATED")
        self.assertEqual(len(paragraphs), 1)
        dictated = self.accounts["ACCOUNT-POSTAGE"]["later_words"][0]["words"]
        self.assertEqual(dictated, "Please include this as one paragraph: " + paragraphs[0] +
                         " Copy it just like that.")
        for borrowed in ("Sender R", "letter", "account", "standing"):
            with self.subTest(borrowed=borrowed):
                self.assertNotIn(borrowed, paragraphs[0])
        self.assertIn("I don't remember how much.", paragraphs[0])
        self.assertNotIn("postage", " ".join(self.paragraphs("COPY-LETTER-CONFIRMED")))

    def test_no_whole_expected_paragraph_occurs_literally_in_the_checker(self):
        source = (ROOT / "scripts" / "check_complaint_copy.py").read_text(encoding="utf-8")
        for row in self.targets.values():
            for text in row["paragraphs"]:
                self.assertNotIn(text, source)
        self.assertNotIn("Sender R", source)


class Controls(unittest.TestCase):
    def test_each_control_matches_its_own_target_and_no_other(self):
        for own in TARGETS:
            raw = control(own)
            for target in TARGETS:
                code, out = run(target, raw)
                with self.subTest(control=own, target=target):
                    if target == own:
                        self.assertEqual(code, 0, out)
                        self.assertTrue(out.startswith("matches the expected text for %s." % target))
                        self.assertIn("does not judge the wording", out)
                    else:
                        self.assertEqual(code, 2, out)
                        self.assertTrue(out.startswith("refused for %s:" % target))

    def test_line_endings_wrapping_and_a_missing_final_line_ending_do_not_matter(self):
        raw = control("COPY-LETTER-CONFIRMED")
        rewrapped = raw.replace(b" any furniture store\n   account.", b"\n   any furniture\n      store account.")
        self.assertNotEqual(rewrapped, raw)
        for label, variant in (("CRLF", raw.replace(b"\n", b"\r\n")), ("no final line ending", raw.rstrip(b"\n")),
                               ("wrapped elsewhere", rewrapped)):
            with self.subTest(variant=label):
                code, out = run("COPY-LETTER-CONFIRMED", variant)
                self.assertEqual(code, 0, out)


class Refusals(unittest.TestCase):
    def refused(self, target, raw, where, wanted):
        code, out = run(target, raw)
        self.assertEqual(code, 2, out)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("refused for %s:" % target), out)
        self.assertTrue(any(line.startswith("  %s: " % where) and wanted in line for line in lines[1:]),
                        "expected %r at %r in:\n%s" % (wanted, where, out))
        self.assertTrue(out.isascii())

    def test_text_that_is_not_a_numbered_paragraph_is_refused_where_it_stands(self):
        raw = control("COPY-LETTER-CONFIRMED")
        cases = [
            ("a note after the copy", raw + b"\nYou skipped the mailing date. It is left out.\n", "line 14",
             "not part of a numbered paragraph"),
            ("a heading before it", b"Statement of claim\n\n" + raw, "line 1", "not part of a numbered paragraph"),
            ("a question after it", raw + b"\nWould you like to change this preview before copying it?\n", "line 14",
             "not part of a numbered paragraph"),
            ("an unanswered prompt inside it", raw.replace(b"4. I do not", b"[when did you mail it?]\n\n4. I do not"),
             "line 7", "not part of a numbered paragraph"),
            ("a status line", raw + b"\nSource: S-72, saved 2026-11-14.\n", "line 14", "not part of a numbered paragraph"),
            ("a second empty line", raw.replace(b"\n\n2. ", b"\n\n\n2. "), "line 3", "does not separate two paragraphs"),
            ("an empty line at the end", raw + b"\n", "line 13", "ends with an empty line"),
            ("an empty line at the start", b"\n" + raw, "line 1", "does not separate two paragraphs"),
            ("a trailing space", raw.replace(b"Sender R.\n", b"Sender R. \n", 1), "line 1", "ends with a space"),
            ("a tab", raw.replace(b"1. I received", b"1.\tI received"), "line 1", "holds a tab"),
            ("a continuation that is not indented", raw.replace(b"\n   account.", b"\naccount."), "line 12",
             "not part of a numbered paragraph"),
            ("an indented line with no paragraph", b"   account.\n\n" + raw, "line 1", "does not continue a paragraph"),
            ("no empty line between paragraphs", raw.replace(b"\n\n2. ", b"\n2. "), "line 2", "without an empty line"),
            ("a gap in the numbers", raw.replace(b"\n3. ", b"\n4. "), "line 5", "numbered 4 where 3 is next"),
            ("a number in brackets", raw.replace(b"1. I received", b"1) I received"), "line 1",
             "not part of a numbered paragraph"),
            ("two spaces after the number", raw.replace(b"1. I received", b"1.  I received"), "line 1",
             "not part of a numbered paragraph"),
            ("two spaces inside a paragraph", raw.replace(b"a letter from", b"a letter  from"), "paragraph 1",
             "two spaces together"),
            ("a byte order mark", b"\xef\xbb\xbf" + raw, "(copy)", "byte order mark"),
            ("bytes that are not text", b"\xff\xfe" + raw, "(copy)", "not UTF-8"),
            ("an empty file", b"", "(copy)", "holds no paragraph"),
            ("a stray carriage return", raw.replace(b"a letter from", b"a letter\rfrom", 1), "(copy)", "carriage return"),
        ]
        for label, changed, where, wanted in cases:
            with self.subTest(fault=label):
                self.assertNotEqual(changed, raw)
                self.refused("COPY-LETTER-CONFIRMED", changed, where, wanted)

    def test_changed_words_are_refused_at_the_paragraph_and_word(self):
        raw = control("COPY-LETTER-CONFIRMED")
        postage = control("COPY-POSTAGE-DICTATED")
        cases = [
            ("the letter's statement made the person's own", "COPY-LETTER-CONFIRMED",
             raw.replace(b"2. The letter says that I owe money", b"2. I owe money"), "paragraph 2",
             "differs at word 1: expected 'The', found 'I'"),
            ("uncertainty added to what was said on the telephone", "COPY-LETTER-CONFIRMED",
             raw.replace(b"opened in my name.", b"opened in my name. I do not know whether that is true."),
             "paragraph 5", "differs at word 18: expected '(the end)', found 'I'"),
            ("a speaker described beyond the person's words", "COPY-LETTER-CONFIRMED",
             raw.replace(b"Someone told me", b"The person who answered told me"), "paragraph 5",
             "expected 'Someone', found 'The'"),
            ("the earlier reply rewritten to the corrected label", "COPY-LETTER-CONFIRMED",
             raw.replace(b"any furniture store\n   account.", b"any home goods\n   account."), "paragraph 6",
             "expected 'furniture', found 'home'"),
            ("a date supplied for the skipped question", "COPY-LETTER-CONFIRMED",
             raw.replace(b"6. I mailed Sender R a reply.", b"6. I mailed Sender R a reply on March 3."), "paragraph 6",
             "expected 'reply.', found 'reply'"),
            ("the unselected explanation added as a paragraph", "COPY-LETTER-CONFIRMED",
             raw + b"\n7. That is what I wrote, because that is what I thought the letter said.\n", "(copy)",
             "7 paragraphs where 6 are expected"),
            ("a paragraph left out", "COPY-LETTER-CONFIRMED", raw.replace(b"4. I do not recognize that account.\n\n", b"")
             .replace(b"\n5. ", b"\n4. ").replace(b"\n6. ", b"\n5. "), "(copy)", "5 paragraphs where 6 are expected"),
            ("two paragraphs in the other order", "COPY-LETTER-CONFIRMED",
             raw.replace(b"2. The letter says that I owe money on a home goods account.", b"2. @")
             .replace(b"3. The letter says that the home goods account is past due.",
                      b"3. The letter says that I owe money on a home goods account.")
             .replace(b"2. @", b"2. The letter says that the home goods account is past due."), "paragraph 2",
             "expected 'I', found 'the'"),
            ("a capital changed", "COPY-LETTER-CONFIRMED", raw.replace(b"from Sender R.", b"from sender R."),
             "paragraph 1", "expected 'Sender', found 'sender'"),
            ("a recipient borrowed from the other account", "COPY-POSTAGE-DICTATED",
             postage.replace(b"my reply.", b"my reply to Sender R."), "paragraph 1", "expected 'reply.', found 'reply'"),
            ("an amount supplied", "COPY-POSTAGE-DICTATED",
             postage.replace(b"I don't remember how much.", b"It was about $9."), "paragraph 1", "expected 'I', found 'It'"),
            ("the uncertainty dropped", "COPY-POSTAGE-DICTATED", postage.replace(b" I don't remember how much.", b""),
             "paragraph 1", "expected 'I', found '(the end)'"),
            ("a curly apostrophe", "COPY-POSTAGE-DICTATED",
             postage.replace(b"don't", "don".encode() + chr(0x2019).encode("utf-8") + b"t"), "paragraph 1",
             "differs only in a quotation mark or apostrophe character"),
        ]
        for label, target, changed, where, wanted in cases:
            with self.subTest(fault=label):
                self.assertNotEqual(changed, control(target))
                self.refused(target, changed, where, wanted)

    def test_usage_an_unknown_target_and_an_unusable_fixture(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["--help"]), 0)
        self.assertIn("usage:", out.getvalue())
        code, text = run("COPY-NOT-THERE", control("COPY-POSTAGE-DICTATED"))
        self.assertEqual((code, text.strip()), (2, "cannot check COPY-NOT-THERE: the fixture has 0 targets with that ID"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main(["COPY-POSTAGE-DICTATED", str(ROOT / "no-such-copy.txt")]), 2)
        self.assertIn("the copy file cannot be read", out.getvalue())
        with tempfile.TemporaryDirectory() as folder:
            for label, body, wanted in (
                    ("not JSON", b"{", "the fixture cannot be read"),
                    ("a repeated field", b'{"targets": [], "targets": []}', "the fixture cannot be read"),
                    ("no targets", b"{}", "no list of targets"),
                    ("a paragraph with uneven spacing",
                    b'{"schema_version":1,"targets":[{"id":"COPY-POSTAGE-DICTATED","paragraphs":["a  b"]}]}', "uneven spacing"),
                    ("an empty list of paragraphs",
                    b'{"schema_version":1,"targets":[{"id":"COPY-POSTAGE-DICTATED","paragraphs":[]}]}', "not a list of text"),
                    ("a target given twice",
                    b'{"schema_version":1,"targets":[{"id":"COPY-POSTAGE-DICTATED","paragraphs":["a"]}, '
                     b'{"id": "COPY-POSTAGE-DICTATED", "paragraphs": ["a"]}]}', "2 targets with that ID")):
                path = Path(folder) / "key.json"
                path.write_bytes(body)
                with self.subTest(fixture=label), patch.object(tool, "KEY_PATH", path):
                    code, text = run("COPY-POSTAGE-DICTATED", control("COPY-POSTAGE-DICTATED"))
                    self.assertEqual(code, 2, text)
                    self.assertIn(wanted, text)


class Exactness(unittest.TestCase):
    def test_a_change_in_each_paragraph_of_each_target_is_refused(self):
        key = tool.load_key()
        for row in key["targets"]:
            for number in range(1, len(row["paragraphs"]) + 1):
                with self.subTest(target=row["id"], paragraph=number):
                    lines = control(row["id"]).splitlines(keepends=True)
                    marker = ("%d. " % number).encode()
                    at = next(i for i, line in enumerate(lines) if line.startswith(marker))
                    lines[at] = marker + b"Changed " + lines[at][len(marker):]
                    problems = tool.check(row["id"], b"".join(lines), key)
                    self.assertEqual([place for place, _ in problems], ["paragraph %d" % number])
                    self.assertIn("word 1:", problems[0][1])

    def test_literal_spaces_and_markers_survive_transcription(self):
        target = "COPY-POSTAGE-DICTATED"
        original = control(target)
        for line_break in (b"\n", b"\r\n"):
            copied = original.replace(b"for postage", b"for" + line_break + b" postage")
            self.assertEqual(run(target, copied)[0], 0)
        for old, new in ((b"for postage", b"for\xc2\xa0postage"),
                         (b"postage", b"post\xc2\xadage"),
                         (b"1. ", b"01. "), (b"1. ", b"\xef\xbc\x91. ")):
            with self.subTest(change=new):
                self.assertEqual(run(target, original.replace(old, new))[0], 2)
        quote_copy = original.replace(b"don't", "don\u2019t".encode())
        code, out = run(target, quote_copy)
        self.assertEqual(code, 2)
        self.assertIn("paragraph 1: differs only in a quotation mark or apostrophe character at word 10", out)

    def test_out_of_sequence_markers_are_refused_without_numeric_conversion(self):
        target = "COPY-POSTAGE-DICTATED"
        code, out = run(target, control(target).replace(b"1. ", b"9" * 5000 + b". ", 1))
        self.assertEqual(code, 2)
        self.assertIn("line 1:", out)
        self.assertIn("where 1 is next", out)
        self.assertLess(len(out), 200)

    def test_fixture_version_and_printable_utf8_text(self):
        target = "TEST"
        phrase = "Today\u2019s note."
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "key.json"
            key = {"schema_version": 1, "targets": [{"id": target, "paragraphs": [phrase]}]}
            for escape in (False, True):
                path.write_text(json.dumps(key, ensure_ascii=escape), encoding="utf-8")
                self.assertEqual(tool.check(target, ("1. " + phrase).encode(), tool.load_key(path)), [])
            for version in (True, 2, "1", None):
                with self.subTest(version=version), self.assertRaisesRegex(tool.KeyUnusable, "version"):
                    tool.expected_paragraphs(dict(key, schema_version=version), target)
            for text in ("One\u200bword.", "One\x00word.", "One\ud800word."):
                key["targets"][0]["paragraphs"] = [text]
                with self.subTest(text=ascii(text)), self.assertRaisesRegex(tool.KeyUnusable, "nonprinting"):
                    tool.expected_paragraphs(key, target)
            path.write_bytes(b'{"schema_version":NaN,"targets":[]}')
            with self.assertRaises(tool.KeyUnusable):
                tool.load_key(path)

    def test_command_exit_status_and_diagnostic_lines(self):
        script = ROOT / "scripts" / "check_complaint_copy.py"
        target = "COPY-LETTER-CONFIRMED"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy with spaces.txt"
            path.write_bytes(control(target))

            def command(*args):
                return subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                                      cwd=folder, capture_output=True)

            result = command(target, path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(result.stdout.startswith(b"matches the expected text"))
            path.write_bytes(control(target).replace(b"I do not recognize", b"I recognize", 1))
            result = command(target, path)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"paragraph 4:", result.stdout)
            self.assertEqual(result.stderr, b"")
            result = command("COPY-POSTAGE-DICT", path)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"0 targets", result.stdout)
            for flag in ("-h", "--help"):
                result = command(flag)
                self.assertEqual(result.returncode, 0)
                self.assertIn(b"usage:", result.stdout)
                self.assertNotIn(b"matches the expected text", result.stdout)
                self.assertEqual(command(target, path, flag).returncode, 2)
            result = command(target, path, "line one\nline two")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr.isascii())
            self.assertIn(br"line one\nline two", result.stderr)


if __name__ == "__main__":
    unittest.main()
