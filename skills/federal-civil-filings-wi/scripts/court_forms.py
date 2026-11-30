#!/usr/bin/env python3
"""Look up the forms page a Wisconsin federal district court publishes for people representing themselves.

    python court_forms.py --court "Eastern District of Wisconsin"
    python court_forms.py --court "W.D. Wis." --json
    python court_forms.py --list

It takes a court that the person has already stated and returns one fixed pointer for it: the title and
address of that court's own forms page, with the project source record it was read from and the day that
record was fetched. It accepts only the spellings listed in references/courts.json, compared without regard
to letter case or extra spaces. It does not work out a court from a city, a county, a case number or any
other text, and it refuses everything else.

It never fetches anything, so it cannot say that the page is unchanged today. It lists no forms and does
not say which form, if any, fits a case. It is not legal advice.

Exit codes: 0 found; 1 the data file is missing or malformed; 2 refused (court not recognized, or bad usage).
"""
import argparse
from datetime import date
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "references" / "courts.json"
REFUSAL = ("the court was not recognized as one of the two this draft covers. Ask the person which court the "
           "case is in; a city, a county, a case number or a cited rule does not establish it. Run with --list "
           "to see the spellings accepted.")
REQUIRED = ("key", "name", "name_sources", "accepted_names", "forms_page")
PAGE_KEYS = ("title", "url", "source_id", "fetched_utc", "date_printed")


class DataProblem(Exception):
    pass


def normalize(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def string_list(value):
    return isinstance(value, list) and bool(value) and all(nonempty(item) for item in value)


def source_id(value):
    return isinstance(value, str) and re.fullmatch(r"S-[1-9][0-9]*", value)


def load(path=DATA):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise DataProblem("cannot read %s: %s" % (Path(path).name, error))
    courts = data.get("courts") if isinstance(data, dict) else None
    if not isinstance(courts, list) or not courts:
        raise DataProblem("courts.json has no courts list")
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise DataProblem("unsupported courts.json version")
    remaining = {"wied", "wiwd"}
    seen = {}
    for court in courts:
        if not isinstance(court, dict) or any(key not in court for key in REQUIRED):
            raise DataProblem("a court entry is missing a required key")
        district = court["key"]
        if not nonempty(district) or district not in remaining:
            raise DataProblem("unknown or repeated court key")
        remaining.remove(district)
        if not nonempty(court["name"]) or not string_list(court["accepted_names"]):
            raise DataProblem("invalid court name or accepted names")
        if not string_list(court["name_sources"]) or not all(source_id(ref) for ref in court["name_sources"]):
            raise DataProblem("invalid court name sources")
        page = court["forms_page"]
        if not isinstance(page, dict) or any(key not in page for key in PAGE_KEYS):
            raise DataProblem("a forms page entry is missing a required key")
        if not nonempty(page["title"]) or not source_id(page["source_id"]):
            raise DataProblem("invalid page title or source id")
        if page["date_printed"] is not None and not nonempty(page["date_printed"]):
            raise DataProblem("invalid printed date")
        try:
            saved = date.fromisoformat(page["fetched_utc"])
            if saved.isoformat() != page["fetched_utc"]:
                raise ValueError
        except (TypeError, ValueError):
            raise DataProblem("invalid UTC save day")
        prefix = "https://www.%s.uscourts.gov/" % district
        address = page["url"]
        if not nonempty(address) or not address.startswith(prefix) or not re.fullmatch(r"[^\s]+", address[len(prefix):]):
            raise DataProblem("invalid district forms page address")
        for name in court["accepted_names"]:
            key = normalize(name)
            if not key or key in seen:
                raise DataProblem("an accepted name is empty or listed twice: %r" % name)
            seen[key] = court
    if remaining:
        raise DataProblem("a district is missing")
    return data, seen


def render(court):
    page = court["forms_page"]
    printed = page["date_printed"] or "none; the page prints no date of its own"
    return "\n".join([
        "Court: %s" % court["name"],
        "Page title: %s" % page["title"],
        "Address: %s" % page["url"],
        "Source: %s, this project's record of that page as saved from the court's website" % page["source_id"],
        "Record saved: %s (UTC). That is when this project saved the page, not a check made now." % page["fetched_utc"],
        "Date printed on the page: %s" % printed,
        "",
        "This is the court's own page of forms for people representing themselves. This tool lists no forms",
        "and does not say which form, if any, fits a case. It did not check the page today, and the court can",
        "change it at any time. Not legal advice.",
    ])


def main(argv=None):
    parser = argparse.ArgumentParser(prog="court_forms", description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--court", action="append", help="the court the person has stated, in one of the accepted spellings")
    group.add_argument("--list", action="store_true", help="print the accepted spellings and exit")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    if args.court and len(args.court) != 1:
        parser.error("give --court once")
    if args.list and args.json:
        parser.error("--json requires --court")
    try:
        _data, names = load()
    except DataProblem as error:
        print("court_forms: data problem: %s" % error, file=sys.stderr)
        return 1
    if args.list:
        courts = []
        for court in names.values():
            if court not in courts:
                courts.append(court)
        for court in courts:
            print(court["name"])
            for name in court["accepted_names"]:
                print("    %s" % name)
        return 0
    court = names.get(normalize(args.court[0]))
    if court is None:
        parser.exit(2, "court_forms: %s\n" % REFUSAL)
    if args.json:
        print(json.dumps({"court": court["name"], "court_key": court["key"], "forms_page": court["forms_page"],
                          "checked_today": False}, indent=2))
    else:
        print(render(court))
    return 0


if __name__ == "__main__":
    sys.exit(main())
