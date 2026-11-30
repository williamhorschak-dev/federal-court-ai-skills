#!/usr/bin/env python3
"""Check the skill folders under skills/ and maintain their manifests.

    python scripts/skill_tools.py validate
    python scripts/skill_tools.py manifest

`validate` reads files only. It checks each skill's front matter, required files, supported single-line local Markdown targets outside fences,
notice copy, manifest and the absence of en and em dashes. It cannot tell whether a skill's instructions are sound, whether a
description makes a host choose the skill, or whether anything in it is legally right.

`manifest` rewrites each skill's MANIFEST.sha256. Review the changes first.

Standard library only. Exit codes: 0 ok; 1 validation errors; 2 bad usage or a file that cannot be read.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
KEYS = {"name", "description", "license", "compatibility", "metadata"}
# Supported subset: single-line inline links/images and single-line reference definitions.
DESTINATION = r"(?:<([^<>\n]+)>|([^()<>\s]+))"
TITLE = r'''(?:[ \t]+(?:"[^"]*"|'[^']*'|\([^()]*\)))?'''
LINK = re.compile(r"\[[^\]]*\]\(" + DESTINATION + TITLE + r"\)")
DEFINITION = re.compile(r"^ {0,3}\[[^\]]+\]:[ \t]*" + DESTINATION + TITLE + r"[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
DASHES = re.compile("[\u2013\u2014]")
TEXT_SUFFIXES = {".md", ".json", ".py", ".txt", ".sha256", ""}


YAML_WORDS = {"yes", "no", "true", "false", "on", "off", "null", "y", "n"}


class FrontMatterError(ValueError):
    pass


def parse_front_matter(text):
    """Read the small subset of YAML this repository uses: single-line `key: value` pairs with plain text starting with an ASCII letter, and a
    `metadata:` mapping of indented `key: "value"` pairs. Anything else is refused, so the result never
    depends on how a fuller YAML reader would treat it."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0] != "---":
        raise FrontMatterError("SKILL.md does not start with a front matter line of three hyphens")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise FrontMatterError("front matter is not closed")
    data, current = {}, None
    for line in lines[1:end]:
        if not line.isprintable():
            raise FrontMatterError("front matter must use printable text")
        if not line.strip():
            raise FrontMatterError("blank line in front matter")
        if line.startswith("  ") and current == "metadata":
            match = re.fullmatch(r'  ([a-z_]+): "([^"\\]*)"', line)
            if not match or match.group(1).lower() in YAML_WORDS or match.group(1) in data["metadata"]:
                raise FrontMatterError("metadata line is not `  key: \"value\"`: %r" % line)
            data["metadata"][match.group(1)] = match.group(2)
            continue
        match = re.fullmatch(r"([a-z_]+):(?: (.*))?", line)
        if not match or match.group(1) in data:
            raise FrontMatterError("front matter line is not `key: value`: %r" % line)
        key, value = match.group(1), match.group(2)
        current = key
        if key == "metadata":
            if value is not None:
                raise FrontMatterError("metadata must be a mapping on the following lines")
            data[key] = {}
            continue
        if value is None or not value.strip():
            raise FrontMatterError("%s has no value" % key)
        if (not re.match(r"[A-Za-z]", value) or value.lower() in YAML_WORDS or value.endswith(":")
                or value != value.strip() or " #" in value or ": " in value):
            raise FrontMatterError("%s uses YAML syntax this reader does not accept; write a plain single line" % key)
        data[key] = value
    return data, end + 1


def markdown_targets(content):
    fence = ""
    for line in content.splitlines():
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            continue
        if marker:
            fence = marker[1]
            continue
        definition = DEFINITION.match(line)
        matches = [definition] if definition else LINK.finditer(line)
        for match in matches:
            yield match[1] or match[2]


def local_target_exists(base, folder, target):
    raw = unquote(target.split("#", 1)[0])
    if "\\" in raw or raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        return False
    current = folder
    for part in raw.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if current == base:
                return False
            current = current.parent
        elif current.is_dir() and any(child.name == part for child in current.iterdir()):
            current = current / part
        else:
            return False
    return current.is_file() and base.resolve() in current.resolve().parents


def skill_dirs():
    if not SKILLS.is_dir():
        return []
    return sorted((path for path in SKILLS.iterdir() if (path / "SKILL.md").is_file()), key=lambda path: path.name)


def skill_files(skill):
    files = []
    # Sort by the path's text, not by the path object: Windows compares paths without regard to
    # letter case and Linux does not, and a manifest must come out the same on both.
    for path in sorted(skill.rglob("*"), key=lambda item: item.relative_to(skill).as_posix()):
        if path.is_symlink():
            raise ValueError("symbolic link in skill: %s" % path.relative_to(ROOT).as_posix())
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            files.append(path)
    return files


def manifest_text(skill):
    lines = []
    for path in skill_files(skill):
        if path.name == "MANIFEST.sha256" and path.parent == skill:
            continue
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        lines.append("%s  %s" % (digest, path.relative_to(skill).as_posix()))
    return "\n".join(lines) + "\n"


def validate_skill(skill):
    errors = []
    say = lambda message: errors.append("%s: %s" % (skill.name, message))
    text = (skill / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    try:
        front, body_start = parse_front_matter(text)
    except FrontMatterError as error:
        return ["%s: %s" % (skill.name, error)]
    for key in sorted(set(front) - KEYS):
        say("unknown front matter key %r" % key)
    name = front.get("name", "")
    if name != skill.name or not NAME.match(name) or len(name) > 64:
        say("name must equal the folder name, use lower-case words joined by hyphens, and be at most 64 characters")
    description = front.get("description", "")
    if not 1 <= len(description) <= 1024:
        say("description must be 1 to 1024 characters; it is %d" % len(description))
    if "compatibility" in front and not 1 <= len(front["compatibility"]) <= 500:
        say("compatibility must be 1 to 500 characters")
    if "metadata" in front and "version" not in front["metadata"]:
        say("metadata has no version")
    if text.count("\n") > 500:
        say("SKILL.md is longer than 500 lines")
    if not text[len("\n".join(text.split("\n")[:body_start])):].strip():
        say("SKILL.md has no body")
    if not (skill / "LICENSE").is_file():
        say("LICENSE is missing")
    elif (skill / "LICENSE").read_bytes().replace(b"\r\n", b"\n") != (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n"):
        say("LICENSE differs from the root LICENSE")
    notice = skill / "LEGAL_NOTICE.md"
    if not notice.is_file():
        say("LEGAL_NOTICE.md is missing")
    elif notice.read_bytes().replace(b"\r\n", b"\n") != (ROOT / "LEGAL_NOTICE.md").read_bytes().replace(b"\r\n", b"\n"):
        say("LEGAL_NOTICE.md differs from the root notice")
    try:
        files = skill_files(skill)
    except ValueError as error:
        return errors + ["%s: %s" % (skill.name, error)]
    for path in files:
        relative = path.relative_to(skill).as_posix()
        if path.suffix not in TEXT_SUFFIXES:
            say("%s: file type not allowed in a skill" % relative)
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            say("%s is not UTF-8 text" % relative)
            continue
        if DASHES.search(content):
            say("%s contains an en dash or an em dash" % relative)
        if path.suffix == ".md":
            for target in markdown_targets(content):
                if re.match(r"[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                if path == notice:
                    # The notice is a byte-for-byte copy of the root notice, so its links are the root's.
                    if not local_target_exists(ROOT, ROOT, target):
                        say("LEGAL_NOTICE.md links to %s, which does not exist in the repository" % target)
                    continue
                if not local_target_exists(skill, path.parent, target):
                    say("%s links to %s, which is not a file inside the skill" % (relative, target))
    manifest = skill / "MANIFEST.sha256"
    if not manifest.is_file():
        say("MANIFEST.sha256 is missing")
    elif manifest.read_text(encoding="utf-8").replace("\r\n", "\n") != manifest_text(skill):
        say("MANIFEST.sha256 does not match the files; review the changes, then run `skill_tools.py manifest`")
    return errors


def notice_links_outside(skill):
    """Relative links in the skill's notice copy that lead outside the skill folder. They resolve in the
    repository and are dead in a copy of the skill installed on its own."""
    notice = skill / "LEGAL_NOTICE.md"
    if not notice.is_file():
        return []
    found = []
    for target in markdown_targets(notice.read_text(encoding="utf-8")):
        if re.match(r"[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
            continue
        if not local_target_exists(skill, skill, target) and target not in found:
            found.append(target)
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(prog="skill_tools", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("validate", "manifest"))
    args = parser.parse_args(argv)
    try:
        skills = skill_dirs()
        if not skills:
            print("skill_tools: no skill folder containing SKILL.md", file=sys.stderr)
            return 1
        if args.command == "manifest":
            for skill in skills:
                (skill / "MANIFEST.sha256").write_text(manifest_text(skill), encoding="utf-8", newline="\n")
                print("wrote %s" % (skill / "MANIFEST.sha256").relative_to(ROOT).as_posix())
            return 0
        errors = [error for skill in skills for error in validate_skill(skill)]
    except (OSError, ValueError) as error:
        print("skill_tools: %s" % error, file=sys.stderr)
        return 2
    for error in errors:
        print("skill_tools: %s" % error, file=sys.stderr)
    if errors:
        return 1
    for skill in skills:
        for target in notice_links_outside(skill):
            print("note: %s: the notice links to %s, which is not in the skill folder; that link is dead when the "
                  "skill is installed on its own" % (skill.name, target))
    print("Validated %d skill folder%s: front matter, required files, supported local Markdown targets, notice copy, manifest and dashes. "
          "This does not show that the instructions are sound or that a host will choose the skill."
          % (len(skills), "" if len(skills) == 1 else "s"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
