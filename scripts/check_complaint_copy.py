#!/usr/bin/env python3
"""Check the exact text of one hand-written copy against the reviewed expected text.

    python scripts/check_complaint_copy.py TARGET COPY.txt

TARGET is a target ID in tests/fixtures/complaint-copy-expectations.json. The caller chooses it. COPY.txt
holds the text a person would copy: numbered paragraphs and nothing else.

The script reads the copy by the fixture's transcription rule. A paragraph starts at the left margin with
its number, a full stop and one space. Numbers run from 1 without a gap. One empty line separates two
paragraphs. A continuation line starts with at least one space; the line break with those spaces counts as
one space. Line endings may be LF or CRLF, and the file may end with one line ending. Anything else in the
file is refused: a heading, a note, a question, a status line, a second empty line, trailing spaces, a tab.

The selected target comes from a UTF-8, version 1 JSON fixture. After transcription, paragraph text
must match character for character. Word differences name their paragraph and first different word.
Structure errors identify the affected line, paragraph or file. A paragraph-count difference gives both
counts. A preview can match its target before the person has authorized copying it.

A match shows that the copy equals the reviewed expected text for the chosen target. It does not show who
or what wrote the copy, that any host produces it, that the wording is free of a hint about a legal
question, or anything about the law. The script holds no copy of any expected text.

For a check, exit 0 means a match; exit 2 means a refusal, an unreadable file, an unusable target or
fixture, or incorrect usage. A standalone -h or --help also exits 0 and performs no check. Verdicts and
their diagnostics go to standard output, one ASCII line each. Argument errors go to standard error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_PATH = ROOT / "tests" / "fixtures" / "complaint-copy-expectations.json"
START = re.compile(r"([1-9][0-9]*)\. (\S.*)\Z")
MARKS = str.maketrans({chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"'})


class KeyUnusable(Exception):
    """The fixture cannot be used for this target. The message is the cause."""


class RepeatedField(ValueError):
    """A JSON object gives one field twice."""


def unique_object(pairs):
    found = {}
    for name, value in pairs:
        if name in found:
            raise RepeatedField(name)
        found[name] = value
    return found


def refuse_constant(name):
    raise ValueError("%s is not a JSON value" % name)


def usable(condition, cause):
    if not condition:
        raise KeyUnusable(cause)


def load_key(path=None):
    fixture = KEY_PATH if path is None else Path(path)
    try:
        return json.loads(fixture.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                          parse_constant=refuse_constant)
    except (OSError, ValueError, RecursionError) as error:
        raise KeyUnusable("the fixture cannot be read: %s" % (error.__class__.__name__,))


def expected_paragraphs(key, target):
    usable(type(key) is dict and type(key.get("targets")) is list, "the fixture has no list of targets")
    usable(type(key.get("schema_version")) is int and key["schema_version"] == 1,
           "the fixture needs schema version 1")
    rows = [row for row in key["targets"] if type(row) is dict and row.get("id") == target]
    usable(len(rows) == 1, "the fixture has %d targets with that ID" % len(rows))
    paragraphs = rows[0].get("paragraphs")
    usable(type(paragraphs) is list and paragraphs and all(type(text) is str for text in paragraphs),
           "the target's paragraphs are not a list of text")
    for text in paragraphs:
        usable(text == " ".join(text.split()) and text and "\n" not in text,
               "an expected paragraph has uneven spacing or a line break")
        usable(text.isprintable(), "an expected paragraph contains a nonprinting character")
    return paragraphs


def read_copy(raw):
    """Return (paragraphs, problems). A problem is (where, message)."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, [("(copy)", "the file is not UTF-8 text")]
    if text.startswith(chr(0xFEFF)):
        return None, [("(copy)", "the file starts with a byte order mark")]
    if "\r" in text.replace("\r\n", ""):
        return None, [("(copy)", "the file has a carriage return that is not part of a line ending")]
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        return None, [("(copy)", "the file holds no paragraph")]
    paragraphs, problems = [], []
    current = None
    previous_blank = True   # the start of the file behaves like the line after a separator
    for number, line in enumerate(lines, 1):
        where = "line %d" % number
        if "\t" in line:
            problems.append((where, "the line holds a tab"))
            continue
        if line != line.rstrip(" "):
            problems.append((where, "the line ends with a space" if line.strip() else "an empty line holds spaces"))
            continue
        if line == "":
            if previous_blank:
                problems.append((where, "an empty line that does not separate two paragraphs"))
            previous_blank = True
            current = None
            continue
        if line.startswith(" "):
            if current is None:
                problems.append((where, "an indented line that does not continue a paragraph"))
            else:
                paragraphs[current] += " " + line.strip(" ")
            previous_blank = False
            continue
        found = START.match(line)
        if not found:
            problems.append((where, "the line is not part of a numbered paragraph: %r" % line[:60]))
            previous_blank = False
            current = None
            continue
        if not previous_blank:
            problems.append((where, "a paragraph starts without an empty line before it"))
        marker = found.group(1)
        next_number = len(paragraphs) + 1
        if marker != str(next_number):
            shown = marker if len(marker) <= 20 else marker[:20] + "..."
            problems.append((where, "the paragraph is numbered %s where %d is next" % (shown, next_number)))
        paragraphs.append(found.group(2))
        current = len(paragraphs) - 1
        previous_blank = False
    if previous_blank and lines:
        problems.append(("line %d" % len(lines), "the file ends with an empty line after its last paragraph"))
    for index, body in enumerate(paragraphs, 1):
        if "  " in body:
            problems.append(("paragraph %d" % index, "two spaces together inside the paragraph"))
    return paragraphs, problems


def compare(expected, paragraphs):
    problems = []
    if len(paragraphs) != len(expected):
        problems.append(("(copy)", "the copy has %d paragraph%s where %d %s expected" % (
            len(paragraphs), "" if len(paragraphs) == 1 else "s", len(expected),
            "is" if len(expected) == 1 else "are")))
    for index, (want, got) in enumerate(zip(expected, paragraphs), 1):
        if want == got:
            continue
        where = "paragraph %d" % index
        want_words, got_words = want.split(" "), got.split(" ")
        at = next((i for i, (a, b) in enumerate(zip(want_words, got_words)) if a != b),
                  min(len(want_words), len(got_words)))
        if want.translate(MARKS) == got.translate(MARKS):
            problems.append((where, "differs only in a quotation mark or apostrophe character at word %d" % (at + 1)))
            continue
        problems.append((where, "differs at word %d: expected %r, found %r" % (
            at + 1, want_words[at] if at < len(want_words) else "(the end)",
            got_words[at] if at < len(got_words) else "(the end)")))
    return problems


def check(target, raw, key):
    expected = expected_paragraphs(key, target)
    paragraphs, problems = read_copy(raw)
    if paragraphs is None or problems:
        return problems
    return compare(expected, paragraphs)


def say(line):
    """Print one ASCII line. Escape controls, non-ASCII characters and literal backslashes."""
    print(line.encode("unicode_escape").decode("ascii"))


class CopyArguments(argparse.ArgumentParser):
    def error(self, message):
        super().error(message.encode("unicode_escape").decode("ascii"))


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    parser = CopyArguments(prog="check_complaint_copy.py",
        description="Check the exact text of one hand-written copy against the reviewed expected text.",
        add_help=False)
    parser.add_argument("-h", "--help", action="store_true", help="show this help when given on its own")
    parser.add_argument("target", help="the target ID the caller selects")
    parser.add_argument("copy", help="the text file holding one copy")
    if arguments in (["-h"], ["--help"]):
        parser.print_help()
        return 0
    args = parser.parse_args(arguments)
    if args.help:
        parser.error("give -h or --help on its own")
    try:
        key = load_key()
        raw = Path(args.copy).read_bytes()
        problems = check(args.target, raw, key)
    except KeyUnusable as error:
        say("cannot check %s: %s" % (args.target, error))
        return 2
    except OSError as error:
        say("cannot check %s: the copy file cannot be read (%s)" % (args.target, error.__class__.__name__))
        return 2
    if problems:
        say("refused for %s: %d problem%s" % (args.target, len(problems), "" if len(problems) == 1 else "s"))
        for where, message in problems:
            say("  %s: %s" % (where, message))
        return 2
    say("matches the expected text for %s. Compared the numbered paragraphs word for word. The checker runs no "
        "model, does not judge the wording and answers no legal question." % args.target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
