"""Write or check docs/NATIONAL-FORMS.md, the readable list of the national form pages the national skill holds.

    python scripts/national_forms_page.py check
    python scripts/national_forms_page.py write

The page is rendered from skills/federal-civil-filings/references/national-forms.json and from nothing
else. `check` compares the page with what the catalog renders to, treating LF and CRLF as equivalent. It
exits 0 on a match, 1 when the page differs and 2 on input or file errors. `write` replaces the
page. Neither command opens a web page. A passing check shows that the page matches the catalog. It does not
show that any address is still what the courts publish.
"""
from datetime import date
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "skills" / "federal-civil-filings" / "references" / "national-forms.json"
PAGE = ROOT / "docs" / "NATIONAL-FORMS.md"
SITE = "https://www.uscourts.gov/forms-rules/forms"
RECORD = re.compile(r"S-[1-9][0-9]*")
PLAIN = re.compile(r"[A-Za-z0-9 ,.()'-]+")
NUMBER = re.compile(r"[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")
CAUTIONS = (
    "This partial list follows catalog order. It recommends no form.",
    "It gives no advice about what to file or whether to file.",
    "It covers no local forms and says nothing about what a court accepts or requires.",
    "Some entries are court documents. Listing a form does not say who should use it.",
    "The national skill gives no help with prisoner filings or specialized complaint help for Social Security or habeas matters.",
    "These links were recorded on the dates shown. The pages may have moved or changed.",
)


class CatalogProblem(Exception):
    pass


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CatalogProblem("duplicate catalog field: %s" % key)
        result[key] = value
    return result


def valid_printed_date(text):
    match = re.fullmatch(r"Effective on ([A-Za-z]+) ([1-9][0-9]?), ([0-9]{4})", text)
    if not match:
        return False
    month, day, year = match.groups()
    try:
        date(int(year), MONTHS.index(month) + 1, int(day))
    except ValueError:
        return False
    return True


def checked(row, form):
    """Keep labels plain, including when a Markdown viewer recognizes bare web addresses."""
    keys = {"title", "url", "source_id", "fetched_utc", "date_printed"} | ({"form_number"} if form else set())
    if not isinstance(row, dict) or set(row) != keys:
        raise CatalogProblem("a catalog row does not have exactly the expected fields")
    if not all(isinstance(row[k], str) for k in keys if k != "date_printed" or form):
        raise CatalogProblem("a catalog value is not text")
    title = row["title"]
    if not PLAIN.fullmatch(title) or title != " ".join(title.split()) or "www." in title.lower():
        raise CatalogProblem("a catalog title cannot be shown safely")
    if not RECORD.fullmatch(row["source_id"]):
        raise CatalogProblem("invalid source record")
    saved = row["fetched_utc"]
    try:
        if date.fromisoformat(saved).isoformat() != saved:
            raise ValueError
    except ValueError as error:
        raise CatalogProblem("invalid UTC save day") from error
    if form:
        if not NUMBER.fullmatch(row["form_number"]) or not valid_printed_date(row["date_printed"]):
            raise CatalogProblem("invalid form number or effective date")
        if not re.fullmatch(re.escape(SITE) + r"/[a-z0-9-]+", row["url"]):
            raise CatalogProblem("a form address is outside the recorded site")
    elif row["url"] != SITE or row["date_printed"] is not None:
        raise CatalogProblem("unexpected index address or printed date")
    return row


def render(catalog):
    """The whole page, from the catalog alone."""
    if (not isinstance(catalog, dict) or set(catalog) != {"schema_version", "note", "index", "forms"}
            or type(catalog["schema_version"]) is not int or catalog["schema_version"] != 1
            or not isinstance(catalog["note"], str)):
        raise CatalogProblem("unexpected catalog schema")
    if not isinstance(catalog["forms"], list) or not catalog["forms"]:
        raise CatalogProblem("the catalog has no list of forms")
    index = checked(catalog["index"], form=False)
    forms = [checked(row, form=True) for row in catalog["forms"]]
    for field in ("url", "source_id"):
        values = [row[field] for row in [index, *forms]]
        if len(set(values)) != len(values):
            raise CatalogProblem("two catalog rows share a %s" % field)
    # The standalone lookup matches titles and numbers in a single case-insensitive set.
    names = set()
    for row in forms:
        for value in (row["title"], row["form_number"]):
            key = " ".join(value.split()).casefold()
            if key in names:
                raise CatalogProblem("ambiguous title or form number: %s" % value)
            names.add(key)
    lines = [
        "# National court forms",
        "",
        "Use **Find on page** to search %d forms by number or title." % len(forms),
        "",
        *["- " + caution for caution in CAUTIONS],
        "",
        "[%s index at U.S. Courts](%s)" % (index["title"], index["url"]) + "\\",
        "%s | Saved %s (UTC) | No date was recorded for the index as a whole." % (index["source_id"], index["fetched_utc"]),
        "",
        "## Individual form pages",
        "",
        "Each S-number identifies a saved page. The two dates show when we saved it and the effective date it printed.",
        "",
    ]
    for row in forms:
        lines.extend([
            "- [%s. %s](%s)" % (row["form_number"], row["title"], row["url"]) + "\\",
            "  %s | Saved %s (UTC) | %s" % (row["source_id"], row["fetched_utc"], row["date_printed"]),
            "",
        ])
    lines.extend([
        "The [source catalog](../skills/federal-civil-filings/references/national-forms.json) also supplies",
        "the national skill's lookup tool.",
        "",
        "General information, not legal advice. William Horschak is not a licensed attorney. Read the",
        "[legal notice](../LEGAL_NOTICE.md).",
    ])
    return "\n".join(lines) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in (["check"], ["write"]):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        page = render(catalog)
    except (OSError, ValueError, CatalogProblem) as problem:
        print("national_forms_page: %s" % problem, file=sys.stderr)
        return 2
    try:
        if argv == ["write"]:
            PAGE.write_bytes(page.encode("utf-8"))
            print("Wrote %s from the catalog. No page was opened." % PAGE.relative_to(ROOT).as_posix())
            return 0
        current = PAGE.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except (OSError, ValueError) as problem:
        print("national_forms_page: %s" % problem, file=sys.stderr)
        return 2
    if current != page:
        print("national_forms_page: docs/NATIONAL-FORMS.md is not what the catalog renders to. Run the write "
              "command and review the change.", file=sys.stderr)
        return 1
    print("docs/NATIONAL-FORMS.md equals what the catalog renders to. No page was opened, so this does not show that "
          "any address is still what the courts publish.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
