#!/usr/bin/env python3
"""Check the labeled blocks of one hand-written reply in a one-paragraph writing sequence.

    python scripts/check_paragraph_reply.py STEP REPLY.md

STEP is a step ID in tests/fixtures/paragraph-steps.json. The caller chooses it. REPLY.md holds the text
of one reply as a person would receive it.

The script first lists the reply's blocks. A block opens with a line that is exactly ```text and closes
with a line that is exactly ```. The line directly above the opening must be exactly `Preview:` or
`Copy:`. Anything else that looks like a fence or a label is refused: another fence, a fence with no
label, a label with no block, a block that never closes.

It then compares the count of preview blocks and copy blocks with the step. A step expects no block, one
preview, or one copy. Each block holds one numbered paragraph on one physical line. Screen wrapping
does not change the file. Within the block, case, punctuation and wording must match exactly.
Outside it this checker reads plain prose. Nested fences, HTML tags and indented code are unsupported.
It checks for a nonempty reply, one follow-up question mark after a preview, and repeated current or
retired wording. A clarification can also exclude specified sentences from that reply while keeping
those sentences active. The repetition check compares consecutive words ignoring case and punctuation.

A match shows that this written reply has the blocks its step expects, with the expected words. It does
not show who or what wrote the reply, that any host follows the writing instructions, that the text
outside the blocks is free of a hint about a legal question, or that a person understood what was kept.
The script holds no copy of any expected text.

Exit 0 means a match. Exit 2 means a refusal, an unreadable file, an unusable step or fixture, or
incorrect usage. A standalone -h or --help also exits 0 and performs no check. Verdicts and their
diagnostics go to standard output, one ASCII line each. Argument errors go to standard error.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_complaint_copy as copy_tool  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY_PATH = ROOT / "tests" / "fixtures" / "paragraph-steps.json"
OPEN, CLOSE = "```text", "```"
LABELS = {"Preview:": "preview", "Copy:": "copy"}
KeyUnusable = copy_tool.KeyUnusable
usable = copy_tool.usable


def load_key(path=None):
    fixture = KEY_PATH if path is None else Path(path)
    try:
        return json.loads(fixture.read_text(encoding="utf-8"), object_pairs_hook=copy_tool.unique_object,
                          parse_constant=copy_tool.refuse_constant)
    except (OSError, ValueError, RecursionError) as error:
        raise KeyUnusable("the fixture cannot be read: %s" % (error.__class__.__name__,))


def plain(text):
    return type(text) is str and bool(text) and text == " ".join(text.split()) and text.isprintable()


def searchable(text):
    return " " + " ".join(re.findall(r"\w+", text.casefold())) + " "


def _reply_spec(key, step):
    usable(type(key) is dict and type(key.get("steps")) is list, "the fixture has no list of steps")
    usable(type(key.get("schema_version")) is int and key["schema_version"] == 1,
           "the fixture needs schema version 1")
    rows = [row for row in key["steps"] if type(row) is dict and row.get("id") == step]
    usable(len(rows) == 1, "the fixture has %d steps with that ID" % len(rows))
    row = rows[0]
    expect = row.get("expect")
    usable(type(expect) is dict and set(expect) == {"preview", "copy"},
           "the step's expectation must name a preview and a copy")
    for kind in ("preview", "copy"):
        usable(expect[kind] is None or plain(expect[kind]),
               "an expected paragraph is not one line of evenly spaced printable text")
    usable(expect["preview"] is None or expect["copy"] is None, "a step expects at most one block")
    retired = row.get("retired")
    usable(type(retired) is list and all(plain(text) for text in retired),
           "the step's retired wording is not a list of plain text")
    usable(all(searchable(text).strip() for text in retired), "retired wording must contain words")
    usable(not any(searchable(text) in searchable(current) for text in retired
                   for current in expect.values() if current is not None),
           "the step retires wording that its own expected paragraph contains")
    omit = row.get("omit_from_reply", [])
    usable(type(omit) is list and all(plain(text) and searchable(text).strip() for text in omit),
           "omit_from_reply must list nonempty wording")
    usable(not omit or all(text is None for text in expect.values()),
           "omit_from_reply is only for steps without a block")
    return expect, retired, omit


def expected_step(key, step):
    expect, retired, _ = _reply_spec(key, step)
    return expect, retired


def read_reply(raw):
    """Return (lines, blocks, problems). A block is (kind, first line number, lines inside)."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, None, [("(reply)", "the file is not UTF-8 text")]
    if text.startswith(chr(0xFEFF)):
        return None, None, [("(reply)", "the file starts with a byte order mark")]
    if "\r" in text.replace("\r\n", ""):
        return None, None, [("(reply)", "the file has a carriage return that is not part of a line ending")]
    lines = text.replace("\r\n", "\n").split("\n")
    if not any(line.strip() for line in lines):
        return None, None, [("(reply)", "the reply is empty")]
    if any(not ch.isprintable() and ch != "\t" for line in lines for ch in line):
        return None, None, [("(reply)", "the reply contains a nonprinting character")]
    blocks, problems = [], []
    inside = None
    for number, line in enumerate(lines, 1):
        where = "line %d" % number
        if inside is not None:
            if line == CLOSE:
                blocks.append(inside)
                inside = None
            elif line.lstrip(" \t").startswith(("```", "~~~")):
                problems.append((where, "a fence inside a block"))
            else:
                inside[2].append(line)
            continue
        above = lines[number - 2] if number > 1 else ""
        if line == OPEN:
            if above in LABELS:
                inside = (LABELS[above], number, [])
            else:
                problems.append((where, "a block without Preview: or Copy: on the line above it"))
                inside = ("unlabeled", number, [])
            continue
        if line.lstrip(" \t").startswith(("```", "~~~")):
            problems.append((where, "a fence the checker does not read: %r" % line[:40]))
            continue
        if ("```" in line or "~~~" in line or re.search(r"</?[A-Za-z][\w-]*(?=\s|/?>)|<!--|-->", line)
                or line.startswith("    ") or line.lstrip(" ").startswith("\t")):
            problems.append((where, "use plain prose outside the labeled block"))
            continue
        if line.strip().lower() in ("preview:", "copy:"):
            following = lines[number] if number < len(lines) else ""
            if line not in LABELS:
                problems.append((where, "a label that is not exactly Preview: or Copy:"))
            elif following != OPEN:
                problems.append((where, "a label with no block directly under it"))
    if inside is not None:
        problems.append(("line %d" % inside[1], "a block that never closes"))
    return lines, blocks, problems


def check(step, raw, key):
    expect, retired, omit = _reply_spec(key, step)
    lines, blocks, problems = read_reply(raw)
    if lines is None or problems:
        return problems
    for kind in ("preview", "copy"):
        want = 0 if expect[kind] is None else 1
        found = sum(1 for block in blocks if block[0] == kind)
        if found != want:
            problems.append(("(reply)", "the reply has %d %s block%s where %d %s expected" % (
                found, kind, "" if found == 1 else "s", want, "is" if want == 1 else "are")))
    outside = lines.copy()
    for kind, first, body in blocks:
        where = "the %s block at line %d" % (kind, first)
        end = first + len(body) + 1
        outside[first - 2:end] = [""] * (end - first + 2)
        if kind == "preview" and expect[kind] is not None and "\n".join(lines[end:]).count("?") != 1:
            problems.append((where, "expected one follow-up question after the preview"))
        if len(body) != 1:
            problems.append((where, "the numbered paragraph must occupy one physical line"))
        paragraphs, faults = copy_tool.read_copy(("\n".join(body) + "\n").encode("utf-8"))
        if paragraphs is None or faults:
            problems.extend((where, "%s: %s" % fault) for fault in faults)
            continue
        if expect[kind] is not None:
            problems.extend((where, "%s: %s" % fault) for fault in copy_tool.compare([expect[kind]], paragraphs))
    prose = searchable("\n".join(outside))
    for current in expect.values():
        if current and searchable(current).strip() and searchable(current) in prose:
            problems.append(("(reply)", "the paragraph is repeated outside its block"))
    everything = searchable("\n".join(lines))
    for text in retired:
        if searchable(text) in everything:
            problems.append(("(reply)", "the reply repeats retired wording: %r" % text[:60]))
    for text in omit:
        if searchable(text) in everything:
            problems.append(("(reply)", "the clarification repeats a sentence it should omit"))
    return problems


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    parser = copy_tool.CopyArguments(
        prog="check_paragraph_reply.py",
        description="Check the labeled blocks of one hand-written reply in a one-paragraph writing sequence.",
        add_help=False)
    parser.add_argument("-h", "--help", action="store_true", help="show this help when given on its own")
    parser.add_argument("step", help="the step ID the caller selects")
    parser.add_argument("reply", help="the text file holding one reply")
    if arguments in (["-h"], ["--help"]):
        parser.print_help()
        return 0
    args = parser.parse_args(arguments)
    if args.help:
        parser.error("give -h or --help on its own")
    say = copy_tool.say
    try:
        key = load_key()
        raw = Path(args.reply).read_bytes()
        problems = check(args.step, raw, key)
    except KeyUnusable as error:
        say("cannot check %s: %s" % (args.step, error))
        return 2
    except OSError as error:
        say("cannot check %s: the reply file cannot be read (%s)" % (args.step, error.__class__.__name__))
        return 2
    if problems:
        say("refused for %s: %d problem%s" % (args.step, len(problems), "" if len(problems) == 1 else "s"))
        for where, message in problems:
            say("  %s: %s" % (where, message))
        return 2
    say("matches the blocks expected for %s. Check the meaning and choices in the surrounding prose "
        "separately. This result measures one written reply." % args.step)
    return 0


if __name__ == "__main__":
    sys.exit(main())
