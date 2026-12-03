"""Check the lawyer referral contacts and keep the skill's reference file equal to them.

    python scripts/referral_reference.py show "New Jersey"
    python scripts/referral_reference.py check
    python scripts/referral_reference.py write
    python scripts/referral_reference.py hold "Wisconsin" 8003629082 "why the number is withheld"

`show` prints one jurisdiction from the checked directory, with its source date and fallback. Use the full name.
`check` checks recorded field formats, jurisdiction coverage and phone consistency. It compares the UTF-8
reference to the rendered contacts, treating LF and CRLF as equivalent. It exits 0 on a match, 1 on a
refusal and 2 for a file, input or command error. `write` regenerates the reference. `hold` withholds one
offered phone: the number moves to the held
list with its reason, and the reference then gives the service's page without the number. It refuses a
jurisdiction or a number that is not there. After `write` or `hold`, review the change, refresh the skill's
manifest and move the test pins.

Editors take a lock next to the contact data; after an interrupted command, confirm no editor is running
and inspect both files before removing the lock. The two replacements in `hold` are separate. The tool
restores the prior reference on an ordinary failure to replace the data. An interrupted process may leave
both versions to reconcile. A simultaneous `check` can see the interval between the two replacements.

No command opens a web page or places a call. A passing check shows that the reference matches the
recorded contacts. It does not show that any recorded contact is still what its operator publishes.
"""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
from datetime import date
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "referral-contacts.json"
REFERENCE = ROOT / "skills" / "federal-complaint-wi" / "references" / "find-a-lawyer.md"

STATES = ("Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho "
          "Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota "
          "Mississippi Missouri Montana Nebraska Nevada").split() + [
    "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma",
    "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah",
    "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming"]
DISTRICT = ["District of Columbia"]
TERRITORIES = ["American Samoa", "Guam", "Northern Mariana Islands", "Puerto Rico", "U.S. Virgin Islands"]
EXPECTED = {name: "state" for name in STATES}
EXPECTED.update({name: "district" for name in DISTRICT})
EXPECTED.update({name: "territory" for name in TERRITORIES})

LINE_KINDS = {"referral_line", "local_referral_line", "locator_line", "office_line_given_for_referrals"}
ROUTE_KINDS = {"online_request", "directory", "list", "service_page"}
WITHHELD_NOTE = "The phone number is withheld until the operator's page is read again. Use the page."
HELP_KIND = "help_line"
DIGITS = re.compile(r"[0-9]{10}\Z")
PHONE_IN_PROSE = re.compile(r"(?<![0-9])(?:\+?1[ .-]?)?(?:\([0-9]{3}\)|[0-9]{3})[ .-]?[0-9]{3}[ .-]?[0-9]{4}(?![0-9])")


def display(digits):
    return "%s-%s-%s" % (digits[:3], digits[3:6], digits[6:])


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def present(value):
    return isinstance(value, str) and bool(value.strip())


def real_day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def web_address(value):
    if not present(value) or re.search(r'[\s<>\\"]', value):
        return False
    try:
        address = urlsplit(value)
        return (address.scheme in {"http", "https"} and bool(address.hostname) and
                address.username is None and address.password is None and
                (address.port is None or address.port > 0))
    except ValueError:
        return False


def clean_prose(value):
    return present(value) and not PHONE_IN_PROSE.search(value)


def check_entry(where, entry, kinds, say):
    if not isinstance(entry, dict):
        say("%s is not an object" % where)
        return
    if not clean_prose(entry.get("name")):
        say("%s needs a name without an embedded phone" % where)
    for key in ("option", "note", "hours", "operator"):
        if entry.get(key) is not None and not clean_prose(entry[key]):
            say("%s needs plain %s text without an embedded phone" % (where, key))
    kind = entry.get("kind")
    if not isinstance(kind, str) or kind not in kinds:
        say("%s has kind %r" % (where, kind))
        return
    phone = entry.get("phone")
    wants_phone = kind in LINE_KINDS or kind == HELP_KIND
    if wants_phone and not (isinstance(phone, str) and DIGITS.match(phone)):
        say("%s needs a phone of ten digits" % where)
    if not wants_phone and phone is not None:
        say("%s is an online route and must carry no phone" % where)
    if entry.get("option") is not None and not wants_phone:
        say("%s has an option without a phone" % where)
    if kind in {HELP_KIND, "locator_line", "office_line_given_for_referrals"} and not present(entry.get("note")):
        say("%s must say what this line is for" % where)
    if not web_address(entry.get("url")):
        say("%s has an address that is not a web address" % where)
    sources = entry.get("sources")
    if not isinstance(sources, list) or not sources or not all(
            web_address(s) for s in sources):
        say("%s needs the pages it was read on" % where)
    elif entry.get("operator_url") is not None:
        if entry["operator_url"] not in sources:
            say("%s gives an official page missing from its recorded sources" % where)
    elif entry.get("url") not in sources:
        say("%s gives an unvisited destination without its official source" % where)
    readers = entry.get("read_by")
    if not isinstance(readers, list) or not readers or not all(present(reader) for reader in readers):
        say("%s does not say who read it" % where)
    if not real_day(entry.get("read_on")):
        say("%s has no day it was read" % where)
    costs = entry.get("costs")
    if not isinstance(costs, list):
        say("%s has no list of costs" % where)
    else:
        for cost in costs:
            if not (isinstance(cost, dict) and clean_prose(cost.get("for")) and clean_prose(cost.get("amount"))):
                say("%s has a cost without what it is for and its amount" % where)


def problems_in(data):
    found = []
    say = found.append
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        return ["the data is not schema version 1"]
    if data.get("call_tested") is not False:
        say("call_tested must be false: no number was called")
    if not real_day(data.get("read_on")):
        say("the data has no day it was read")
    fallback = data.get("fallback")
    if not (isinstance(fallback, dict) and clean_prose(fallback.get("name"))
            and web_address(fallback.get("url")) and urlsplit(fallback["url"]).scheme == "https"
            and (fallback.get("note") is None or clean_prose(fallback["note"]))
            and real_day(fallback.get("read_on")) and isinstance(fallback.get("read_by"), list)
            and fallback["read_by"] and all(present(reader) for reader in fallback["read_by"])):
        say("the data has no fallback directory")
    places = data.get("jurisdictions")
    if not isinstance(places, list):
        return found + ["the data has no list of jurisdictions"]
    names = [place.get("name") for place in places if isinstance(place, dict)]
    if sorted(names, key=str) != sorted(EXPECTED):
        say("the jurisdictions are not the 50 states, the District of Columbia and five territories, once each")
    offered, withheld = {}, {}
    for place in places:
        if not isinstance(place, dict):
            say("a jurisdiction is not an object")
            continue
        name = place.get("name")
        if not isinstance(name, str) or name not in EXPECTED:
            say("invalid jurisdiction name %r" % name)
            continue
        if EXPECTED.get(name) != place.get("kind"):
            say("%s has kind %r" % (name, place.get("kind")))
        check_entry("%s, first route" % name, place.get("first"), LINE_KINDS | ROUTE_KINDS, say)
        shown = [place.get("first")]
        for key, kinds in (("lines", LINE_KINDS), ("routes", ROUTE_KINDS), ("help_lines", {HELP_KIND})):
            entries = place.get(key)
            if not isinstance(entries, list):
                say("%s has no list of %s" % (name, key))
                continue
            for position, entry in enumerate(entries):
                check_entry("%s, %s %d" % (name, key, position), entry, kinds, say)
            if key != "routes":
                shown.extend(entries)
        for entry in shown:
            if isinstance(entry, dict) and isinstance(entry.get("phone"), str):
                offered.setdefault(entry["phone"], []).append(name)
        for key, text in (("held", "reason"), ("not_referral_lines", "what")):
            rows = place.get(key)
            if not isinstance(rows, list):
                say("%s has no list of %s" % (name, key))
                continue
            for row in rows:
                if not (isinstance(row, dict) and isinstance(row.get("phone"), str) and DIGITS.match(row["phone"])
                        and present(row.get(text))):
                    say("%s has a %s row without ten digits and a %s" % (name, key, text))
                else:
                    withheld.setdefault(row["phone"], []).append(name)
    for phone in sorted(set(offered) & set(withheld)):
        say("%s is offered for %s and withheld for %s" % (display(phone), ", ".join(offered[phone]),
                                                          ", ".join(withheld[phone])))
    for phone, where in sorted(offered.items()):
        if len(where) > 1:
            say("%s is offered more than once: %s" % (display(phone), ", ".join(where)))
    for text in strings(data):
        if not text.isascii():
            say("a value is not plain ASCII: %r" % text[:60])
        if not text.isprintable():
            say("a value holds a control character: %r" % text[:60])
    return found


def sentence(text):
    text = text.strip()
    return text if text.endswith((".", "?", "!")) else text + "."


def phone_words(entry):
    shown = display(entry["phone"])
    option = (", " + entry["option"]) if entry.get("option") else ""
    return "Phone: [%s](tel:+1%s)%s." % (shown, entry["phone"], option)


def detail_lines(entry, data, indent):
    lines = []
    if entry.get("operator") and entry["operator"] != entry["name"]:
        lines.append("%s- Operator: %s" % (indent, sentence(entry["operator"])))
    if entry.get("phone"):
        lines.append("%s- %s" % (indent, phone_words(entry)))
    if entry.get("hours"):
        lines.append("%s- Hours: %s" % (indent, sentence(entry["hours"])))
    if entry.get("note"):
        lines.append("%s- %s" % (indent, sentence(entry["note"])))
    for cost in entry.get("costs") or []:
        lines.append("%s- Cost, as the operator states it: %s: %s" % (indent, cost["for"], sentence(cost["amount"])))
    lines.append("%s- Page: <%s>" % (indent, entry["url"]))
    if entry.get("operator_url") and entry["operator_url"] != entry["url"]:
        lines.append("%s- Official source: <%s>" % (indent, entry["operator_url"]))
    if entry.get("read_on") != data["read_on"]:
        lines.append("%s- Read on %s." % (indent, entry["read_on"]))
    return lines


def render(data):
    out = [
        "# Find a lawyer through a referral service or directory",
        "",
        "This file lists where a person can start looking for a lawyer in each state, the District of Columbia",
        "and five territories. Use the link or number for the named service and area. The recorded source",
        "date is %s unless an entry gives another day. Nobody called any number. An operator can change" % data["read_on"],
        "its details at any time.",
        "",
        "A listing does not show that any lawyer takes a kind of case, is admitted to any court, or offers free",
        "help. A referral service is not free legal aid, and this file lists no legal aid provider.",
        "",
        "Use the entry for the place where the person wants to find a lawyer. That can differ from where they",
        "live.",
        "",
        "If an entry does not help: %s, <%s>. %s" % (data["fallback"]["name"], data["fallback"]["url"],
                                                    sentence(data["fallback"].get("note") or "A directory")),
        "",
        "How to read an entry: **Start with** gives a first contact. Check its coverage before calling.",
        "**More referral lines** are additional numbers. **Local referral lines** serve the area named. **Other",
        "routes** are online. Under **Help with the service**, each number lists the help its operator offers.",
        "",
    ]
    order = {name: position for position, name in enumerate(STATES + DISTRICT + TERRITORIES)}
    for place in sorted(data["jurisdictions"], key=lambda item: order[item["name"]]):
        out.extend(place_lines(place, data))
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def place_lines(place, data):
    out = []
    out.append("## %s" % place["name"])
    out.append("")
    out.append("**Start with:** %s" % sentence(place["first"]["name"]))
    out.append("")
    out.extend(detail_lines(place["first"], data, ""))
    groups = (
        ("More referral lines", [e for e in place["lines"] if e["kind"] != "local_referral_line"]),
        ("Local referral lines", [e for e in place["lines"] if e["kind"] == "local_referral_line"]),
        ("Other routes", place["routes"]),
        ("Help with the service", place["help_lines"]),
    )
    for title, entries in groups:
        if not entries:
            continue
        out.append("")
        out.append("**%s:**" % title)
        out.append("")
        for entry in entries:
            out.append("- %s" % sentence(entry["name"]))
            out.extend(detail_lines(entry, data, "  "))
    return out


def load():
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate contact data key: %s" % key)
            result[key] = value
        return result
    return json.loads(DATA.read_text(encoding="utf-8"), object_pairs_hook=unique)


class Refused(Exception):
    pass


def hold(data, place_name, phone, reason):
    """Return a copy of the data in which one offered phone is withheld and its page is still given.

    Raises Refused when the place or the phone is not there, or no reason is given.
    """
    if not present(reason) or not reason.isascii() or not reason.isprintable():
        raise Refused("a reason in one line of plain text is required")
    if not DIGITS.match(phone or ""):
        raise Refused("the phone must be ten digits")
    data = json.loads(json.dumps(data))
    places = [place for place in data["jurisdictions"] if place["name"] == place_name]
    if len(places) != 1:
        raise Refused("no jurisdiction named %r" % place_name)
    place = places[0]

    def page_of(entry):
        return dict(entry, kind="service_page", phone=None, option=None, hours=None, costs=[], note=WITHHELD_NOTE)

    found = None
    if place["first"].get("phone") == phone:
        found = place["first"]
        place["first"] = page_of(found)
    else:
        for key in ("lines", "help_lines"):
            for entry in place[key]:
                if entry.get("phone") == phone:
                    found = entry
                    place[key].remove(entry)
                    shown = [place["first"]] + place["lines"] + place["routes"] + place["help_lines"]
                    if not any((other["name"], other["url"]) == (entry["name"], entry["url"]) for other in shown):
                        place["routes"].append(page_of(entry))
                    break
            if found:
                break
    if found is None:
        raise Refused("%s is not an offered phone for %s" % (phone, place_name))
    held = {"name": found["name"], "phone": phone, "reason": reason.strip(), "url": found["url"]}
    if found.get("operator"):
        held["operator"] = found["operator"]
    place["held"].append(held)
    return data


@contextmanager
def edit_lock():
    """Serialize local write/hold commands before either reads the source data."""
    path = DATA.with_suffix(".lock")
    try:
        stream = path.open("x", encoding="ascii")
    except FileExistsError:
        raise Refused("another editor holds %s; if it stopped, inspect both files before removing the lock" % path)
    try:
        with stream:
            stream.write("referral_reference\n")
        yield
    finally:
        path.unlink()


def stage(path, contents, cleanup):
    if path.is_symlink():
        raise Refused("refusing to replace a symbolic link: %s" % path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        cleanup.callback(temporary.unlink, missing_ok=True)
        stream.write(contents)
    if path.exists():
        temporary.chmod(path.stat().st_mode & 0o777)
    return temporary


def checked(data):
    faults = problems_in(data)
    if faults:
        raise Refused("\n".join(faults))


def apply_command(command, details):
    data = load()
    checked(data)
    text = render(data)
    if command in {"check", "show"}:
        if REFERENCE.read_bytes().decode("utf-8").replace("\r\n", "\n") != text:
            raise Refused("the reference differs from the recorded contacts; review it before running write")
        places = data["jurisdictions"]
        if command == "show":
            wanted = " ".join(details[0].split()).casefold()
            place = next((p for p in places if p["name"].casefold() == wanted), None)
            if place is None:
                raise Refused("use a full state, district or territory name, for example New Jersey or Puerto Rico")
            print("\n".join(place_lines(place, data)))
            print("\nRecorded on %s unless a different date is shown. Nobody called any number." % data["read_on"])
            fallback = data["fallback"]
            print("If the local route does not help, see %s: <%s>." % (fallback["name"], fallback["url"]))
            return
        phones = sum(1 for place in places for entry in [place["first"]] + place["lines"] if entry.get("phone"))
        print("Checked %d jurisdictions and %d referral phones; the reference equals the recorded contacts. No page "
              "was opened and no number was called, so this does not show that a contact is current." % (len(places), phones))
        return

    with ExitStack() as cleanup:
        if command == "write":
            os.replace(stage(REFERENCE, text.encode("utf-8"), cleanup), REFERENCE)
            print("wrote the reference; review it, then refresh the skill's manifest")
            return

        original = REFERENCE.read_bytes()
        if original.decode("utf-8").replace("\r\n", "\n") != text:
            raise Refused("the reference differs from the recorded contacts; review the existing change first")
        updated = hold(data, *details)
        checked(updated)
        reference = stage(REFERENCE, render(updated).encode("utf-8"), cleanup)
        data_file = stage(DATA, (json.dumps(updated, indent=2, ensure_ascii=True) + "\n").encode("utf-8"), cleanup)
        backup = stage(REFERENCE, original, cleanup)
        os.replace(reference, REFERENCE)
        try:
            os.replace(data_file, DATA)
        except OSError:
            os.replace(backup, REFERENCE)
            raise
        print("withheld %s for %s; review both files, refresh the skill's manifest and move the test pins."
              % (display(details[1]), details[0]))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="referral_reference", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("show", "check", "write", "hold"))
    parser.add_argument("details", nargs="*", help="show: a jurisdiction; hold: a jurisdiction, ten digits and a reason")
    args = parser.parse_args(argv)
    arity = {"show": 1, "check": 0, "write": 0, "hold": 3}
    if len(args.details) != arity[args.command]:
        print("referral_reference: %s takes %d argument(s) after the command" %
              (args.command, arity[args.command]), file=sys.stderr)
        return 2
    try:
        with (edit_lock() if args.command in {"write", "hold"} else nullcontext()):
            apply_command(args.command, args.details)
    except Refused as error:
        print("referral_reference: refused: %s" % error, file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print("referral_reference: file or input error: %s" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
