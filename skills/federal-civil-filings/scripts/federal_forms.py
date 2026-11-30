#!/usr/bin/env python3
"""Look up a forms page the federal courts publish: the national forms page, one national form page, or a district's own page.

    python federal_forms.py --national
    python federal_forms.py --form "Civil Cover Sheet"
    python federal_forms.py --form "AO 440" --json
    python federal_forms.py --court "Eastern District of Wisconsin"
    python federal_forms.py --list-forms
    python federal_forms.py --list-courts

`--national` returns the federal courts' national forms page. `--form` takes the title or the form number of
a national form that the person has already named and returns that form's page. `--court` takes a district
court that the person has already stated and returns that court's own forms page for people representing
themselves. Each answer is one fixed pointer: a title and an address, with the project source record it was
read from, the day that record was saved and the date the page prints.

It accepts only the titles, form numbers and court spellings listed in references/national-forms.json and
references/courts.json. It ignores letter case and extra spaces and accepts the printed apostrophe in S-63. It does not choose a form
from a description of a problem, does not work out a court from a city, a county or a case number, and
refuses everything else. This project has read the pages of two district courts only. A refusal for any
other court means the project holds no record of that court's pages, not that the court has none.

It never fetches anything, so it cannot say that a page is unchanged today. It does not say which form, if
any, fits a case, or that any court accepts a form. It is not legal advice.

Exit codes: 0 found; 1 a data file is missing, changed or malformed; 2 refused (not recognized, or bad usage).
"""
import argparse
from datetime import date
import hashlib
import json
import re
import sys
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / "references"
COURTS = REFERENCES / "courts.json"
FORMS = REFERENCES / "national-forms.json"
NATIONAL_PREFIX = "https://www.uscourts.gov/"
DISTRICTS = ("wied", "wiwd")
# The repository manifest normalizes CRLF to LF for cross-platform installations.
COURTS_SHA256 = "225c44379a8ffe2eedb71235b124cf03019ad06bdbab39cfd495b7c81c9175da"
FORMS_SHA256 = "484b348c5a71e210c482574928c32ddf4a5298776a542b710c150646e348dcbd"
COURT_REFUSAL = ("the court was not recognized as one whose pages this project has read. The project has read the "
                 "pages of two district courts only; run with --list-courts to see them and the spellings accepted. "
                 "If the person has not said which court the case is in, ask; a city, a county, a case number or a "
                 "cited rule does not establish it. For any federal district court, --national gives the federal "
                 "courts' national forms page.")
FORM_REFUSAL = ("the form was not recognized as a national form page this project holds a record of. Give the title "
                "or the form number exactly as the person named it; run with --list-forms to see the pages held. "
                "This tool does not choose a form from a description of a problem. --national gives the federal "
                "courts' national forms page, where the courts list their forms.")
COURT_KEYS = ("key", "name", "name_sources", "accepted_names", "forms_page")
PAGE_KEYS = ("title", "url", "source_id", "fetched_utc", "date_printed")
FORM_KEYS = PAGE_KEYS + ("form_number",)
CAUTION = ("This tool did not check the page today, and the courts can change it at any time. It does not say "
           "which form, if any, fits a case. Not legal advice.")


class DataProblem(Exception):
    pass


def normalize(text):
    # S-63 uses a typographic apostrophe on the page and ASCII in the register.
    text = " ".join(text.split()).replace("\u2019", "'")
    return text.lower() if text.isascii() else ""


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def string_list(value):
    return isinstance(value, list) and bool(value) and all(nonempty(item) for item in value)


def source_id(value):
    return isinstance(value, str) and re.fullmatch(r"S-[1-9][0-9]*", value)


def read_json(path, expected_digest):
    try:
        content = Path(path).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected_digest:
            raise DataProblem("packaged reference differs from its reviewed copy")
        data = json.loads(content.decode("utf-8"))
    except (OSError, ValueError) as error:
        raise DataProblem("cannot read %s: %s" % (Path(path).name, error))
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise DataProblem("unsupported %s version" % Path(path).name)
    return data


def check_page(page, keys, prefix, what):
    if not isinstance(page, dict) or set(page) != set(keys):
        raise DataProblem("%s does not have exactly the expected keys" % what)
    if not nonempty(page["title"]) or not source_id(page["source_id"]):
        raise DataProblem("%s has an invalid title or source id" % what)
    if page["date_printed"] is not None and not nonempty(page["date_printed"]):
        raise DataProblem("%s has an invalid printed date" % what)
    try:
        saved = date.fromisoformat(page["fetched_utc"])
        if saved.isoformat() != page["fetched_utc"]:
            raise ValueError
    except (TypeError, ValueError):
        raise DataProblem("%s has an invalid UTC save day" % what)
    address = page["url"]
    if not nonempty(address) or not address.startswith(prefix) or not re.fullmatch(r"[^\s]+", address[len(prefix):]):
        raise DataProblem("%s has an address outside %s" % (what, prefix))


def load_courts(path=None):
    data = read_json(COURTS if path is None else path, COURTS_SHA256)
    courts = data.get("courts")
    if not isinstance(courts, list) or not courts:
        raise DataProblem("courts.json has no courts list")
    remaining, names = set(DISTRICTS), {}
    for court in courts:
        if not isinstance(court, dict) or any(key not in court for key in COURT_KEYS):
            raise DataProblem("a court entry is missing a required key")
        district = court["key"]
        if not nonempty(district) or district not in remaining:
            raise DataProblem("unknown or repeated court key")
        remaining.remove(district)
        if not nonempty(court["name"]) or not string_list(court["accepted_names"]):
            raise DataProblem("invalid court name or accepted names")
        if not string_list(court["name_sources"]) or not all(source_id(ref) for ref in court["name_sources"]):
            raise DataProblem("invalid court name sources")
        check_page(court["forms_page"], PAGE_KEYS, "https://www.%s.uscourts.gov/" % district, "a district forms page")
        for name in court["accepted_names"]:
            key = normalize(name)
            if not key or key in names:
                raise DataProblem("an accepted name is empty or listed twice: %r" % name)
            names[key] = court
    if remaining:
        raise DataProblem("a district is missing")
    return courts, names


def load_forms(path=None):
    data = read_json(FORMS if path is None else path, FORMS_SHA256)
    check_page(data.get("index"), PAGE_KEYS, NATIONAL_PREFIX, "the national forms page")
    forms = data.get("forms")
    if not isinstance(forms, list) or not forms:
        raise DataProblem("national-forms.json has no forms list")
    lookup, sources = {}, {data["index"]["source_id"]}
    for form in forms:
        check_page(form, FORM_KEYS, NATIONAL_PREFIX, "a national form page")
        if not nonempty(form["form_number"]) or form["date_printed"] is None:
            raise DataProblem("a national form page has no form number or no printed date")
        if form["source_id"] in sources:
            raise DataProblem("a source record is used twice")
        sources.add(form["source_id"])
        for name in (form["title"], form["form_number"]):
            key = normalize(name)
            if key in lookup:
                raise DataProblem("a title or form number is listed twice: %r" % name)
            lookup[key] = form
    return data["index"], forms, lookup


def page_lines(page):
    printed = page["date_printed"] or "none; the page prints no date of its own"
    return [
        "Page title: %s" % page["title"],
        "Address: %s" % page["url"],
        "Source: %s, this project's record of that page as saved from the courts' website" % page["source_id"],
        "Record saved: %s (UTC). That is when this project saved the page, not a check made now." % page["fetched_utc"],
        "Date printed on the page: %s" % printed,
    ]


def render_court(court):
    return "\n".join(["Court: %s" % court["name"]] + page_lines(court["forms_page"]) + [
        "",
        "This is the court's own page of forms for people representing themselves. This tool lists no forms.",
        CAUTION,
    ])


def render_national(index):
    return "\n".join(["Publisher: the federal courts' national website, www.uscourts.gov"] + page_lines(index) + [
        "",
        "This is the national forms page. This project has not read any district court's own pages except those",
        "of the courts that --list-courts names. " + CAUTION,
    ])


def render_form(form):
    return "\n".join(["Form number: %s" % form["form_number"]] + page_lines(form) + [
        "",
        "This is the national page for the form the person named. The tool returned it because the name or number",
        "matched, not because the form fits anything. " + CAUTION,
    ])


class LookupParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse can quote arbitrary input, including an address, on malformed calls.
        self.exit(2, "federal_forms: invalid arguments. Use --help for accepted options.\n")


def main(argv=None):
    parser = LookupParser(prog="federal_forms", description=__doc__.splitlines()[0], allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--national", action="count", default=0, help="print the federal courts' national forms page")
    group.add_argument("--form", action="append", help="the title or number of a national form the person has named")
    group.add_argument("--court", action="append", help="the district court the person has stated, in an accepted spelling")
    group.add_argument("--list-forms", action="count", default=0, help="print the national form pages held and exit")
    group.add_argument("--list-courts", action="count", default=0, help="print the courts whose pages were read and exit")
    parser.add_argument("--json", action="count", default=0, help="print the result as JSON")
    args = parser.parse_args(argv)
    if any(count > 1 for count in (args.national, args.list_forms, args.list_courts, args.json)):
        parser.error("repeated option")
    for value, flag in ((args.form, "--form"), (args.court, "--court")):
        if value and len(value) != 1:
            parser.error("give %s once" % flag)
    if args.json and (args.list_forms or args.list_courts):
        parser.error("--json requires --national, --form or --court")
    try:
        courts, names = load_courts()
        index, forms, lookup = load_forms()
    except DataProblem as error:
        print("federal_forms: data problem: %s" % error, file=sys.stderr)
        return 1
    if args.list_courts:
        for court in courts:
            print(court["name"])
            for name in court["accepted_names"]:
                print("    %s" % name)
        return 0
    if args.list_forms:
        print("Catalog of saved pages. Some entries are court documents or concern specialized proceedings.")
        print("An entry does not tell you who uses it or whether to file it.")
        for form in forms:
            print("%s | %s | %s" % (form["form_number"], form["title"], form["source_id"]))
        print("\nThese are the national form pages this project holds a record of. The list is not every form the "
              "courts publish, and it does not say which form, if any, fits a case.")
        return 0
    if args.national:
        result, text = {"national_forms_page": index, "checked_today": False}, render_national(index)
    elif args.form:
        form = lookup.get(normalize(args.form[0]))
        if form is None:
            parser.exit(2, "federal_forms: %s\n" % FORM_REFUSAL)
        result, text = {"national_form_page": form, "checked_today": False}, render_form(form)
    else:
        court = names.get(normalize(args.court[0]))
        if court is None:
            parser.exit(2, "federal_forms: %s\n" % COURT_REFUSAL)
        result = {"court": court["name"], "court_key": court["key"], "forms_page": court["forms_page"],
                  "checked_today": False}
        text = render_court(court)
    print(json.dumps(result, indent=2) if args.json else text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
