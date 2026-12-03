"""Check the lawyer referral contacts, the reference rendered from them and the instructions for using them.

The tests compare the skill's reference with docs/referral-contacts.json and hold the instructions whole.
They show that the packaged numbers are the recorded numbers, that a withheld or never-offered number is
nowhere in the skill, that a changed number changes one place, and that a withheld number leaves the
service's page.

A green run does not show that any recorded contact is still what its operator publishes, that a number
connects, what a host says to a person, or how a telephone link behaves in a screen reader. No test opens
a web page or places a call.
"""
import copy
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import referral_reference as tool  # noqa: E402
import skill_tools  # noqa: E402

SKILL = ROOT / "skills" / "federal-complaint-wi"
REFERENCE = SKILL / "references" / "find-a-lawyer.md"

# A pin moves only in a change that says what moved it and why.
DATA_PIN = "2ad2aade3aa3476b75ff6e62ab5165b17916bda696c4d33fb1a32497c7b64f5c"

FIND = """\
When a person asks how to find a lawyer, read [find-a-lawyer.md](references/find-a-lawyer.md).
It lists a starting point in each state, the District of Columbia and five territories.

- Use the place where the person asks to look. Do not infer this from their home, court or
  account. If they give two possible places without choosing one, offer both, labeled. If
  they give no preference or options, ask which state, district or territory they want to
  search. They can use the American Bar Association's directory without answering.
- Do not ask for the story, a name, an address or a case number. Send nothing about the
  person anywhere. If they also ask for a form map, handle that request separately.
- For a general request, start with the place's recorded service or directory and its page.
  For a named local program that is listed, start with its own entry. If the person asks
  for an access option or says why they cannot use the usual route, give the matching
  option first when the reference lists one. Keep the purpose, geographic limits, hours,
  menu option, extension and any stated caller restriction with the number. Make the readable phone
  number the text of one telephone link. Describe office and locator lines by their purpose.
  For a number under "Help with the service", say what the operator offers by phone. If the
  entry directs people elsewhere to request a referral, give that same service's stated
  route. Say whether the line takes referral requests only when the entry tells you.
- If the starting route is online, identify it as a directory, form or service page as
  listed. A missing intake number means the file has no number to give for that route.
  Use only numbers offered for that purpose in the reference. For county-dependent or
  partial coverage, give the starting page and its stated extent. The person may name a
  county or area if it would change the route. Do not imply the list covers every county
  or promise that every county has a program.
- Give a cost only when the entry states it and only for the step it describes. If the
  cost is unknown, say so and give the operator's page. Keep referral intake, the first
  consultation, later fees and legal aid distinct. Add no amounts. The file lists no
  legal aid provider.
- Attribute each contact to its operator and link the operator's page. If a bar sends
  readers to an outside directory or intake form, label the destination and also give the
  bar's own page when available. State the recorded read date once for contacts sharing
  a date. Operators can change their details. If giving a phone, say no one here called it.
- If the place is outside the file, the listing does not serve the area, or a route fails
  and the reference lists no usable alternative, give the American Bar Association
  directory listed in the reference.
  Do not promise that it lists a service for that place.
- Give referrals on request. A declined assessment alone is no reason to offer one.
  Name a service, never an individual lawyer. Do not tell a person they need a lawyer,
  suggest a service for the merits of their case, promise representation or make a
  statement about admission to a court.
"""

RULE = """\
- **Referral contacts are a narrow exception.** For lawyer referral contacts only, the project
  may read public pages of state, territorial and local bar associations, referral services
  they run or certify, state and federal courts, state governments and the American Bar
  Association's referral directory. Record a service's name and operator, its published
  phone or online route, the line's purpose, callers and areas served, any cost the operator
  states, the operator's page and the date read in `docs/referral-contacts.json`. Attribute
  each contact to its operator and link the operator's own page. Record it as published;
  place no call. Copy no text of a bar's page into a skill beyond a service's name and
  contact details. Court forms, rules and every legal proposition keep the four-host rule
  and single adoption. The skill names a service and never a lawyer, promises no
  representation, says nothing about a lawyer's admission to a court, and sends no part
  of a person's account anywhere. Decision 32 of 2026-11-18 is a product decision and
  makes no claim of legal clearance.
"""


def words(text):
    return " ".join(text.split())


def spellings(digits):
    a, b, c = digits[:3], digits[3:6], digits[6:]
    return {digits, "%s-%s-%s" % (a, b, c), "(%s) %s-%s" % (a, b, c), "(%s)%s-%s" % (a, b, c),
            "%s.%s.%s" % (a, b, c), "%s %s %s" % (a, b, c), "1-%s-%s-%s" % (a, b, c), "+1%s" % digits}


def quiet(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = tool.main(argv)
    return code, out.getvalue(), err.getvalue()


def place_section(text, name):
    marker = "\n## %s\n" % name
    if text.count(marker) != 1:
        raise AssertionError("Expected one section for " + name)
    return text.split(marker, 1)[1].split("\n## ", 1)[0]


class RecordedContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = tool.DATA.read_bytes().replace(b"\r\n", b"\n")
        cls.data = json.loads(cls.raw.decode("utf-8"))
        cls.places = {place["name"]: place for place in cls.data["jurisdictions"]}
        cls.reference = REFERENCE.read_text(encoding="utf-8").replace("\r\n", "\n")

    def shown(self, place):
        return [place["first"]] + place["lines"] + place["help_lines"]

    def test_the_contacts_are_the_reviewed_file_and_the_check_passes(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), DATA_PIN)
        self.assertEqual(tool.problems_in(self.data), [])
        code, out, err = quiet(["check"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("does not show that a contact is current", out)

    def test_every_jurisdiction_has_a_first_route_and_call_testing_is_recorded_as_false(self):
        self.assertEqual(len(self.places), 56)
        self.assertIs(self.data["call_tested"], False)
        kinds = {"state": 0, "district": 0, "territory": 0}
        for place in self.places.values():
            kinds[place["kind"]] += 1
            first = place["first"]
            with self.subTest(place=place["name"]):
                self.assertTrue(first["url"].startswith("http"))
                self.assertIn(first["kind"], tool.LINE_KINDS | tool.ROUTE_KINDS)
                for entry in self.shown(place) + place["routes"]:
                    self.assertTrue(entry["sources"])
                    self.assertTrue(tool.real_day(entry["read_on"]))
        self.assertEqual(kinds, {"state": 50, "district": 1, "territory": 5})

    def test_the_reference_is_exactly_what_the_contacts_render_to(self):
        self.assertEqual(self.reference, tool.render(self.data))
        self.assertEqual(skill_tools.validate_skill(SKILL), [])

    def test_each_visible_phone_and_telephone_link_matches_the_recorded_digits(self):
        pattern = r"Phone: \[([0-9]{3}-[0-9]{3}-[0-9]{4})\]\(tel:\+1([0-9]{10})\)"
        links = re.findall(pattern, self.reference)
        offered = sorted(entry["phone"] for place in self.places.values() for entry in self.shown(place)
                         if entry["phone"])
        self.assertEqual(len(offered), 74)
        self.assertEqual(sorted(dialed for _, dialed in links), offered)
        for plain, dialed in links:
            with self.subTest(number=plain):
                self.assertEqual(plain.replace("-", ""), dialed)
        self.assertEqual(self.reference.count("tel:"), len(links))
        other_text = re.sub(pattern, "", self.reference)
        self.assertIsNone(re.search(r"(?:\([0-9]{3}\)|[0-9]{3})[ .-]?[0-9]{3}[ .-]?[0-9]{4}", other_text))

    def test_recorded_phones_pages_and_first_service_appear_within_their_jurisdiction(self):
        for name, place in self.places.items():
            text = place_section(self.reference, name)
            with self.subTest(place=name):
                self.assertEqual(sorted(re.findall(r"tel:\+1(\d{10})", text)),
                                 sorted(e["phone"] for e in self.shown(place) if e["phone"]))
                self.assertIn("**Start with:** %s" % tool.sentence(place["first"]["name"]), text)
                for entry in self.shown(place) + place["routes"]:
                    self.assertIn("Page: <%s>" % entry["url"], text)

    def test_eight_common_spellings_of_each_withheld_and_never_offered_number_are_absent(self):
        kept_out = {}
        for place in self.places.values():
            for row in place["held"]:
                kept_out[row["phone"]] = "held: " + row["reason"]
            for row in place["not_referral_lines"]:
                kept_out[row["phone"]] = "never: " + row["what"]
        self.assertEqual(len(kept_out), 35)
        self.assertIn("8007287788", kept_out)   # the Wisconsin number for people not looking for a lawyer
        self.assertIn("8009283111", kept_out)   # the Kansas number that is not on the Kansas Bar's own page
        self.assertIn("2126267373", kept_out)   # the English line seen in the earlier page representations
        self.assertNotIn("9176343609", kept_out)   # the English line labeled in both direct browser views
        packaged = {path.relative_to(SKILL).as_posix(): path.read_text(encoding="utf-8")
                    for path in SKILL.rglob("*") if path.is_file()}
        for digits, why in kept_out.items():
            for name, text in packaged.items():
                for spelling in spellings(digits):
                    with self.subTest(number=digits, file=name, why=why[:40]):
                        self.assertNotIn(spelling, text)

    def test_wisconsin_is_as_the_final_reviewer_read_it(self):
        place = self.places["Wisconsin"]
        first = place["first"]
        self.assertEqual((first["phone"], first["kind"], first["hours"]),
                         ("8003629082", "referral_line", "Monday to Friday, 8:00 a.m. to 5:00 p.m."))
        self.assertEqual(first["url"], "https://www.wisbar.org/forpublic/ineedalawyer/pages/i-need-a-lawyer.aspx")
        self.assertIn("final reviewer", first["read_by"])
        self.assertEqual([(c["for"], c["amount"]) for c in first["costs"]],
                         [("speaking with a legal assistant by phone", "free"),
                          ("a first 30-minute consultation with the lawyer, when the person mentions the referral",
                           "no more than $20")])
        self.assertEqual([(c["for"], c["amount"]) for route in place["routes"] for c in route["costs"]],
                         [("the online referral", "$30, non-refundable")])
        text = place_section(self.reference, "Wisconsin")
        self.assertEqual(text.count("Phone: [800-362-9082](tel:+18003629082)."), 1)
        self.assertEqual(text.count("Cost, as the operator states it:"), 3)

    def test_a_route_that_depends_on_the_county_says_so_and_an_online_only_place_has_no_phone(self):
        for name in ("New Jersey", "Pennsylvania"):
            with self.subTest(place=name):
                self.assertEqual(self.places[name]["first"]["kind"], "list")
                self.assertIn("The route depends on the county.", self.places[name]["first"]["note"])
        for name in ("Ohio", "Tennessee"):
            with self.subTest(place=name):
                self.assertIn("The route depends on the area.", self.places[name]["first"]["note"])
        for name in ("Delaware", "Maine", "Idaho", "Utah"):
            with self.subTest(place=name):
                self.assertEqual([e for e in self.shown(self.places[name]) if e["phone"]], [])
                self.assertNotIn("tel:", place_section(self.reference, name))
        option = self.places["Pennsylvania"]["lines"][0]
        self.assertEqual((option["phone"], option["option"]), ("8009320311", "option 2"))
        self.assertIn("Phone: [800-932-0311](tel:+18009320311), option 2.", self.reference)

    def test_kansas_help_includes_people_without_internet(self):
        section = place_section(self.reference, "Kansas")
        self.assertIn("**Help with the service:**", section)
        intake, help_line = section.split("**Help with the service:**")
        self.assertIn("online form", intake)
        self.assertNotIn("7858618826", intake)
        self.assertIn("[785-861-8826](tel:+17858618826)", help_line)
        self.assertIn("without internet service", help_line)
        self.assertNotIn("does not take referral requests", self.reference)
        self.assertIn("For questions only", place_section(self.reference, "New York"))

    def test_kansas_and_ocean_county_costs_apply_to_the_referral(self):
        kansas = self.places["Kansas"]
        ocean = next(e for e in self.places["New Jersey"]["lines"] if e["phone"] == "7322403666")
        for entry in (kansas["first"], ocean):
            self.assertEqual(entry["costs"], [{"for": "the referral", "amount": "free"}])
            self.assertIn("Cost, as the operator states it: the referral: free.",
                          "\n".join(tool.detail_lines(entry, self.data, "")))
        self.assertEqual(kansas["help_lines"][0]["costs"], [])
        self.assertIn("consultation fees", kansas["first"]["note"])

    def test_clark_county_office_and_unconfirmed_route_stay_out_of_the_guide(self):
        washington = self.places["Washington"]
        section = place_section(self.reference, "Washington")
        self.assertIn(washington["first"]["url"], section)
        self.assertIn("county-bar-associations", washington["first"]["url"])
        self.assertNotIn("southwest-washington-lawyer-referral", section)
        self.assertIn("3606955975", {entry["phone"] for entry in washington["held"]})
        self.assertNotIn("tel:+13606955975", section)

    def test_a_help_line_is_labeled_and_never_the_first_route(self):
        helps = [(place["name"], entry) for place in self.places.values() for entry in place["help_lines"]]
        self.assertEqual(sorted(name for name, _ in helps),
                         ["Kansas", "Kentucky", "Maryland", "New Jersey", "New York", "Ohio", "Rhode Island",
                          "Tennessee", "Wyoming"])
        for name, entry in helps:
            text = place_section(self.reference, name)
            with self.subTest(place=name):
                self.assertIsNone(self.places[name]["first"]["phone"])
                before, after = text.split("**Help with the service:**", 1)
                self.assertNotIn(entry["phone"], before.replace("-", ""))
                self.assertIn("tel:+1" + entry["phone"], after)
                self.assertIn(tool.sentence(entry["note"]), after)

    def test_local_contacts_keep_their_purpose_and_conflicting_digits_stay_off_the_page(self):
        kentucky = self.places["Kentucky"]
        self.assertEqual([entry["phone"] for entry in kentucky["help_lines"]], ["8597811525"])
        self.assertIn("online", kentucky["help_lines"][0]["note"])
        new_york = self.places["New York"]
        request_page = "https://www.nycbar.org/get-legal-help/our-services/request-a-lawyer/"
        contact_page = "https://www.nycbar.org/get-legal-help/about-us/contact-us/"
        for digits, language in (("2126267374", "Spanish"), ("9176343609", "English")):
            with self.subTest(language=language):
                entry = next(entry for entry in new_york["lines"] if entry["phone"] == digits)
                self.assertIn("New York City Bar", entry["name"])
                self.assertIn(language, entry["name"])
                self.assertIn(language, entry["note"])
                self.assertEqual(entry["url"], request_page)
                self.assertEqual(sorted(entry["sources"]), [contact_page, request_page])
                section = self.reference.split("\n## New York\n")[1].split("\n## ")[0]
                item = section.split("- %s." % entry["name"])[1].split("\n- ")[0]
                self.assertIn("(tel:+1%s)" % digits, item)
                self.assertIn("in %s" % language, item)
        for state, conflicting in (("Minnesota", {"6127526677", "6127526699"}),
                                   ("New York", {"2126267373"})):
            with self.subTest(state=state):
                place = self.places[state]
                self.assertTrue(conflicting.issubset({row["phone"] for row in place["held"]}))
                self.assertTrue(conflicting.isdisjoint({row["phone"] for row in self.shown(place)}))

    def test_city_bar_consultation_cost_follows_all_three_routes(self):
        city = self.places["New York"]
        entries = {entry["name"]: entry for entry in city["lines"] + city["routes"]}
        names = (
            "New York City Bar Legal Referral Service, English-language intake",
            "New York City Bar Legal Referral Service, Spanish-language intake",
            "New York City Bar, Legal Referral Service request page",
        )
        reason = "first consultation with a lawyer referred by the City Bar (up to 30 minutes)"
        amount = "$35 or free, depending on the type of case"
        for name in names:
            with self.subTest(route=name):
                self.assertEqual(entries[name]["costs"], [{"for": reason, "amount": amount}])
                section = place_section(self.reference, "New York")
                item = section.split("- " + name + ".\n", 1)[1].split("\n- ", 1)[0]
                self.assertIn("Cost, as the operator states it: %s: %s." % (reason, amount), item)
        self.assertEqual(self.reference.count("Cost, as the operator states it:"), 29)

    def test_reread_contacts_keep_their_intake_channels_and_fee_conditions(self):
        expected = [
            ("New Jersey", "lines", "7328280053", "local_referral_line", "https://www.mcbalaw.com/page/findalawyer",
             "extension 100", "up to $35"),
            ("New Jersey", "lines", "8568484589", "local_referral_line", "https://gcbanj.org/lawyer-referral/",
             None, "nominal fee"),
            ("New Jersey", "help_lines", "2017984708", "help_line", "https://hcbalaw.com/lawyers-referral/",
             None, None),
            ("Washington", "lines", "2062677100", "office_line_given_for_referrals",
             "https://www.kcba.org/?pg=Hire-a-Lawyer", None, "advance deposit"),
            ("Texas", "lines", "5128724400", "local_referral_line", "https://txlrs.org/faq", None, "if offered"),
        ]
        for state, group, digits, kind, url, option, cost_fragment in expected:
            with self.subTest(state=state, digits=digits):
                entry, = [item for item in self.places[state][group] if item["phone"] == digits]
                self.assertEqual((entry["kind"], entry["url"], entry["option"]), (kind, url, option))
                self.assertEqual(entry["read_on"], "2026-11-20")
                if cost_fragment:
                    self.assertIn(cost_fragment, str(entry["costs"]))
                else:
                    self.assertEqual(entry["costs"], [])
        jersey = self.places["New Jersey"]
        middlesex = next(row for row in jersey["lines"] if row["phone"] == "7328280053")
        self.assertIsNone(middlesex["hours"])
        hudson = next(row for row in jersey["routes"] if row["name"].startswith("Hudson"))
        self.assertIsNone(hudson["phone"])
        self.assertEqual(hudson["costs"], [{"for": "the referral service, for up to three names", "amount": "$35"}])
        washington = next(row for row in self.places["Washington"]["lines"] if row["phone"] == "2062677100")
        self.assertIn("no email", washington["note"])
        texas = next(row for row in self.places["Texas"]["lines"] if row["phone"] == "5128724400")
        self.assertIn("Austin", texas["name"])
        missouri = next(row for row in self.places["Missouri"]["routes"] if row["name"].startswith("Springfield"))
        self.assertEqual((missouri["kind"], missouri["phone"], missouri["costs"][0]["amount"]),
                         ("directory", None, "up to $100"))
        for state, digits in [("Washington", "2062677010"), ("New Jersey", "2017982727"),
                              ("Texas", "8886356050"), ("Missouri", "4178312783")]:
            with self.subTest(state=state, withheld=digits):
                self.assertIn(digits, {row["phone"] for row in self.places[state]["held"]})
                self.assertNotIn("tel:+1" + digits, self.reference)

    def test_three_local_services_are_bound_to_their_own_pages(self):
        expected = (
            ("Kentucky", "Central Kentucky Lawyer Referral Service", "8592258644",
             "https://www.fcba.com/central-kentucky-lawyer-referral-service/"),
            ("Texas", "Jefferson County Bar Association, lawyer referral service", "4098358438",
             "https://www.jcba.org/page/LawyerReferral"),
            ("Texas", "Houston Lawyer Referral Service", "7132379429", "https://www.hlrs.org/"),
        )
        for state, name, digits, page in expected:
            with self.subTest(service=name):
                place = self.places[state]
                entry = next(entry for entry in place["lines"] if entry["phone"] == digits)
                self.assertEqual((entry["name"], entry["kind"], entry["url"]), (name, "local_referral_line", page))
                self.assertIn(page, entry["sources"])
                self.assertEqual(entry["read_by"], ["independent reviewer (state bar list only)",
                                                    "final reviewer (operator page)",
                                                    "second reviewer (operator page)"])
                self.assertNotIn(digits, {row["phone"] for row in place["held"]})
                self.assertNotIn(name, [route["name"] for route in place["routes"]])
                item = place_section(self.reference, state).split("- " + name + ".\n", 1)[1].split("\n- ", 1)[0]
                self.assertIn("(tel:+1%s)" % digits, item)
                self.assertIn("Page: <%s>" % page, item)
        # The Houston number on the State Bar's list was not on the service's own page and stays held.
        self.assertIn("8002894577", {row["phone"] for row in self.places["Texas"]["held"]})

    def test_central_kentucky_differentiates_the_referral_and_the_consultation(self):
        name = "Central Kentucky Lawyer Referral Service"
        entry = next(e for e in self.places["Kentucky"]["lines"] if e["name"] == name)
        self.assertEqual(entry["operator"], "Fayette County Bar Association")
        self.assertEqual(entry["costs"], [{"for": "referral", "amount": "free"},
                                          {"for": "first consultation of up to 30 minutes",
                                           "amount": "the attorney may charge $50"}])
        item = place_section(self.reference, "Kentucky").split("- " + name + ".\n", 1)[1].split("\n- ", 1)[0]
        self.assertIn("Cost, as the operator states it: referral: free.", item)
        self.assertIn("first consultation of up to 30 minutes: the attorney may charge $50.", item)
        self.assertIn("no free representation", item)
        self.assertIn("reviews requests Monday through Friday", item)
        self.assertIsNone(entry["hours"])  # Times describe request review, not phone availability.

    def test_houston_places_the_legal_matter_in_the_service_area(self):
        name = "Houston Lawyer Referral Service"
        item = place_section(self.reference, "Texas").split("- " + name + ".\n", 1)[1].split("\n- ", 1)[0]
        self.assertIn("legal matter in the Houston metropolitan area", item)
        self.assertIn("Harris, Montgomery, Fort Bend, Brazoria and Galveston counties among the areas", item)

    def test_three_ohio_referral_numbers_are_bound_to_their_own_pages(self):
        court_list = "https://www.supremecourt.ohio.gov/docs/AttySvcs/LawyerReferral/referral/LRIS.pdf"
        expected = (
            ("Akron Bar Association", "3302535038", "local_referral_line", "https://www.akronbar.org/?pg=LRS",
             ("the service fee, including up to 30 minutes with a participating attorney", "$30, non-refundable")),
            ("Cincinnati Bar Association", "5133818359", "local_referral_line",
             "https://www.cincybar.org/LRS/Request-Form",
             ("the first half-hour of a consultation with an attorney on the service", "$50")),
            ("Medina County Bar Association", "3307259794", "local_referral_line",
             "https://www.medinabar.org/Page/?Page=Referrals",
             ("a 30-minute consultation with an attorney, due at the consultation", "$25")),
        )
        place = self.places["Ohio"]
        section = place_section(self.reference, "Ohio")
        for operator, digits, kind, page, cost in expected:
            with self.subTest(service=operator):
                name = operator + ", lawyer referral service"
                entry = next(entry for entry in place["lines"] if entry["phone"] == digits)
                self.assertEqual((entry["name"], entry["operator"], entry["kind"], entry["url"]),
                                 (name, operator, kind, page))
                self.assertEqual(sorted(entry["sources"]), sorted([court_list, page]))
                self.assertEqual(entry["read_by"], ["independent reviewer (court list only)",
                                                    "final reviewer (operator page)",
                                                    "second reviewer (operator page)"])
                self.assertEqual(entry["costs"], [{"for": cost[0], "amount": cost[1]}])
                self.assertNotIn(digits, {row["phone"] for row in place["held"]})
                item = section.split("- " + name + ".\n", 1)[1].split("\n- ", 1)[0]
                self.assertIn("(tel:+1%s)" % digits, item)
                self.assertIn("Operator: %s." % operator, item)
                self.assertIn("Cost, as the operator states it: %s: %s." % cost, item)
                self.assertIn("Page: <%s>" % page, item)
        hours = {entry["phone"]: entry["hours"] for entry in place["lines"]}
        self.assertEqual(hours["3307259794"], "Monday to Friday, 8:30 a.m. to 4:30 p.m.")
        self.assertIsNone(hours["3302535038"])
        self.assertIsNone(hours["5133818359"])
        akron = section.split("- Akron Bar Association, lawyer referral service.\n", 1)[1].split("\n- ", 1)[0]
        self.assertIn("by voicemail", akron)
        self.assertIn("Summit, Medina, Portage and Wayne counties", akron)

    def test_toledo_pairs_its_number_with_disability_help_and_its_form_with_the_consultation_fee(self):
        place = self.places["Ohio"]
        page = "https://www.toledobar.org/?pg=Lawyer-Referral"
        court = "https://www.supremecourt.ohio.gov/docs/AttySvcs/LawyerReferral/referral/LRIS.pdf"
        entries = [row for row in place["routes"] + place["help_lines"] if row.get("operator") == "Toledo Bar Association"]
        self.assertEqual(len(entries), 2)
        route, help_line = entries
        self.assertEqual((route["kind"], route["phone"]), ("online_request", None))
        self.assertEqual((help_line["kind"], help_line["phone"], help_line["hours"]), ("help_line", "4192429363", None))
        for entry in entries:
            self.assertEqual(entry["url"], page)
            self.assertCountEqual(entry["sources"], [court, page])
            self.assertIn("second reviewer (operator page)", entry["read_by"])
        self.assertEqual(help_line["costs"], [])
        self.assertEqual(route["costs"], [{"for": "a first 30-minute office consultation, paid to the attorney",
                                          "amount": "often $40"}])
        section = place_section(self.reference, "Ohio")
        before, help_section = section.split("**Help with the service:**")
        self.assertNotIn("4192429363", before)
        self.assertIn("because of a disability", help_section)
        self.assertEqual(help_section.count("[419-242-9363](tel:+14192429363)"), 1)
        other = before.split("**Other routes:**")[1]
        item = other.split("- " + route["name"] + ".\n")[1].split("\n- ")[0]
        self.assertIn("questionnaire", item)
        self.assertIn("often $40", item)
        self.assertNotIn("tel:", item)

    def test_ohio_routes_keep_the_limits_a_caller_uses_to_choose_a_service(self):
        place = self.places["Ohio"]
        notes = {row["operator"]: row["note"] for row in place["lines"] + place["routes"] if "operator" in row}
        expected = {
            "Akron Bar Association": ("up to a week", "eviction", "online", "fee waiver"),
            "Cincinnati Bar Association": ("help", "Hamilton, Butler, Warren and Clermont"),
            "Dayton Bar Association": ("Montgomery County", "full fees"),
            "Mahoning County Bar Association": ("email", "Mahoning and Trumbull"),
            "Medina County Bar Association": ("Medina County", "private attorneys"),
            "Stark County Bar Association": ("numbers differ", "limited parts", "very limited parts"),
            "Toledo Bar Association": ("Lucas County", "surrounding counties", "email"),
        }
        for operator, phrases in expected.items():
            with self.subTest(operator=operator):
                for phrase in phrases:
                    self.assertIn(phrase, notes[operator])
        self.assertIn("Cincinnati service for Butler County", place["first"]["note"])

    def test_four_ohio_numbers_stay_withheld_and_one_conflicting_number_is_recorded(self):
        place = self.places["Ohio"]
        held = {row["phone"]: row for row in place["held"]}
        self.assertEqual(sorted(held), ["3304530685", "3304530686", "3307462933", "5138966671", "9372227902"])
        shown = {entry["phone"] for entry in self.shown(place)}
        self.assertTrue(shown.isdisjoint(held))
        self.assertIn("different final digit", held["3304530685"]["reason"])
        self.assertIn("differs by one digit", held["3304530686"]["reason"])
        self.assertIn("only in the bar's contact block", held["9372227902"]["reason"])
        self.assertIn("says to email the bar", held["3307462933"]["reason"])
        self.assertIn("could not be opened", held["5138966671"]["reason"])
        routes = {route["name"]: route for route in place["routes"]}
        self.assertEqual(sorted(routes), [
            "Dayton Bar Association, lawyer referral service",
            "Mahoning County Bar Association, lawyer referral service",
            "Stark County Bar Association, lawyer referral service",
            "Toledo Bar Association, online lawyer referral request"])
        for name, route in routes.items():
            with self.subTest(route=name):
                expected_kind = "online_request" if route["operator"] == "Toledo Bar Association" else "service_page"
                self.assertEqual((route["kind"], route["phone"]), (expected_kind, None))
                self.assertIn(route["url"], route["sources"])
                self.assertIn("final reviewer (operator page)", route["read_by"])
                self.assertIn("second reviewer (operator page)", route["read_by"])
        # No page route for Butler County: its operator's site was not read.
        self.assertNotIn("Butler", " ".join(routes))
        section = place_section(self.reference, "Ohio")
        stark = section.split("- Stark County Bar Association, lawyer referral service.\n", 1)[1].split("\n- ", 1)[0]
        self.assertNotIn("tel:", stark)
        self.assertIn("Cost, as the operator states it: a half-hour consultation with an attorney, "
                      "due at the consultation: $30.", stark)

    def test_a_changed_number_changes_that_place_only(self):
        changed = copy.deepcopy(self.data)
        place = next(p for p in changed["jurisdictions"] if p["name"] == "Wisconsin")
        place["first"]["phone"] = "8005550100"
        self.assertEqual(tool.problems_in(changed), [])
        text = tool.render(changed)
        before, after = self.reference.splitlines(), text.splitlines()
        self.assertEqual(len(before), len(after))
        differing = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(differing, [("- Phone: [800-362-9082](tel:+18003629082).",
                                      "- Phone: [800-555-0100](tel:+18005550100).")])
        self.assertNotIn("8003629082", text.replace("-", ""))

    def test_a_withheld_number_leaves_the_service_page_and_takes_the_number_out(self):
        original = copy.deepcopy(self.data)
        for name, digits, group in (("Wisconsin", "8003629082", "first"), ("Florida", "8883055291", "lines"),
                                    ("Kansas", "7858618826", "help_lines")):
            with self.subTest(place=name):
                page = next(e["url"] for p in [self.places[name]] for e in self.shown(p) if e["phone"] == digits)
                held = tool.hold(self.data, name, digits, "the operator's page no longer shows it")
                self.assertEqual(tool.problems_in(held), [])
                text = tool.render(held)
                for spelling in spellings(digits):
                    self.assertNotIn(spelling, text)
                self.assertIn("Page: <%s>" % page, place_section(text, name))
                place = next(p for p in held["jurisdictions"] if p["name"] == name)
                self.assertIn(digits, [row["phone"] for row in place["held"]])
                if group == "first":
                    self.assertEqual((place["first"]["kind"], place["first"]["phone"]), ("service_page", None))
                    self.assertIn(tool.WITHHELD_NOTE, place_section(text, name))
                    self.assertNotIn("Cost, as the operator states it: speaking", text)
        self.assertEqual(self.data, original, "holding returns a copy")
        data = copy.deepcopy(self.data)
        place = next(p for p in data["jurisdictions"] if p["name"] == "Wisconsin")
        local = dict(place["first"], name="Example local service", kind="local_referral_line", phone="2025550101")
        place["lines"].append(local)
        result = tool.hold(data, "Wisconsin", local["phone"], "under review")
        state = next(p for p in result["jurisdictions"] if p["name"] == "Wisconsin")
        self.assertIn((local["name"], local["url"]), [(row["name"], row["url"]) for row in state["routes"]])

    def test_the_tool_refuses_what_it_should(self):
        for args, wanted in ((("Atlantis", "8003629082", "reason"), "no jurisdiction"),
                             (("Wisconsin", "8005550100", "reason"), "not an offered phone"),
                             (("Wisconsin", "800-362-9082", "reason"), "ten digits"),
                             (("Wisconsin", "8003629082", " "), "reason")):
            with self.subTest(args=args):
                with self.assertRaises(tool.Refused) as caught:
                    tool.hold(self.data, *args)
                self.assertIn(wanted, str(caught.exception))
        self.assertEqual(quiet(["hold", "Wisconsin"])[0], 2)
        self.assertEqual(quiet(["check", "extra"])[0], 2)
        faults = {
            "a referral line with no phone": lambda d: d["jurisdictions"][0]["first"].update(phone=None),
            "an online route with a phone": lambda d: next(
                p for p in d["jurisdictions"] if p["name"] == "Delaware")["first"].update(phone="3025550100"),
            "a number both offered and withheld": lambda d: next(
                p for p in d["jurisdictions"] if p["name"] == "Wisconsin")["not_referral_lines"].append(
                    {"phone": "8003629082", "what": "x"}),
            "a number offered under two places": lambda d: next(
                p for p in d["jurisdictions"] if p["name"] == "Illinois")["first"].update(phone="8003629082"),
            "a missing jurisdiction": lambda d: d["jurisdictions"].pop(),
            "a help line with no label": lambda d: next(
                p for p in d["jurisdictions"] if p["name"] == "Kansas")["help_lines"][0].update(note=None),
            "a call marked as tested": lambda d: d.update(call_tested=True),
            "a dash that is not plain": lambda d: d["jurisdictions"][0]["first"].update(name="A " + chr(0x2013) + " B"),
            "an entry with no source page": lambda d: d["jurisdictions"][0]["first"].update(sources=[]),
        }
        for label, break_it in faults.items():
            with self.subTest(fault=label):
                broken = copy.deepcopy(self.data)
                break_it(broken)
                self.assertTrue(tool.problems_in(broken))

    def test_fields_used_in_public_replies_have_valid_types_dates_and_purpose(self):
        cases = [
            ("default date", lambda d, e: d.update(read_on="2026-19-78")),
            ("reader", lambda d, e: e.update(read_by=[""])),
            ("source link", lambda d, e: e.update(url="https://example.org/changed")),
            ("non-public address", lambda d, e: e.update(url="https:///missing-host")),
            ("alternate phone in prose", lambda d, e: e.update(note="Call 202 555 0101")),
            ("carriage return", lambda d, e: e.update(note="First\rsecond")),
            ("hours as a number", lambda d, e: e.update(hours=3)),
            ("no purpose", lambda d, e: e.update(kind="locator_line", note=None)),
            ("bad cost type", lambda d, e: e.update(costs=[{"for":"intake", "amount":3}])),
            ("wrong list type", lambda d, e: d["jurisdictions"][0].update(lines={})),
            ("name as a list", lambda d, e: d["jurisdictions"][0].update(name=[])),
            ("kind as a list", lambda d, e: e.update(kind=[])),
            ("duplicate within one place", lambda d, e: d["jurisdictions"][0]["lines"].append(dict(e))),
            ("unrecorded operator URL", lambda d, e: e.update(operator_url="https://example.org/operator")),
        ]
        for label, mutate in cases:
            with self.subTest(label=label):
                data = copy.deepcopy(self.data)
                mutate(data, data["jurisdictions"][0]["first"])
                self.assertTrue(tool.problems_in(data))

    def test_fallback_points_to_the_recorded_aba_directory(self):
        self.assertEqual(self.data["fallback"]["url"],
                         "https://www.americanbar.org/groups/lawyer_referral/resources/lawyer-referral-directory/")

    def test_outside_destination_keeps_the_operator_name_and_own_page(self):
        entry = dict(self.places["Wisconsin"]["first"], operator="Example Bar", operator_url="https://example.org/bar",
                     url="https://intake.example.org/start", sources=["https://example.org/bar"])
        issues = []
        tool.check_entry("example", entry, tool.LINE_KINDS, issues.append)
        self.assertEqual(issues, [])
        lines = tool.detail_lines(entry, self.data, "")
        self.assertIn("- Operator: Example Bar.", lines)
        self.assertIn("- Official source: <https://example.org/bar>", lines)
        self.assertIn("- Page: <%s>" % entry["url"], lines)
        entry["operator_url"] = None
        tool.check_entry("example", entry, tool.LINE_KINDS, issues.append)
        self.assertTrue(issues)

    def test_two_operator_pages_bind_their_published_phones_to_the_right_state(self):
        # Recorded directly during the independent review, separately from the generated directory.
        for name, url, digits in (
            ("Illinois", "https://www.isba.org/public/phonereferral", "2175255297"),
            ("Michigan", "https://lrs.michbar.org/LRS-Info/Legal-Information", "8009680738"),
        ):
            with self.subTest(name=name):
                first = self.places[name]["first"]
                self.assertEqual((first["url"], first["phone"]), (url, digits))

    def test_hold_handles_files_together_and_preserves_the_reason(self):
        args = ["hold", "Wisconsin", "8003629082", "the service changed"]
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "contacts.json"
            reference = Path(folder) / "reference.md"
            data.write_bytes(self.raw)
            original_ref = self.reference.replace("\n", "\r\n").encode()
            reference.write_bytes(original_ref)
            with patch.object(tool, "DATA", data), patch.object(tool, "REFERENCE", reference):
                self.assertEqual(quiet(["check"])[0], 0)
                bare_cr = original_ref.replace(b"\r\n", b"\r", 1)
                reference.write_bytes(bare_cr)
                self.assertEqual((quiet(["check"])[0], quiet(args)[0]), (1, 1))
                self.assertEqual((data.read_bytes(), reference.read_bytes()), (self.raw, bare_cr))
                reference.write_bytes(b"draft")
                self.assertEqual(quiet(args)[0], 1)
                self.assertEqual((data.read_bytes(), reference.read_bytes()), (self.raw, b"draft"))
                reference.write_bytes(original_ref)
                replace = os.replace
                def fail_at_data(src, dest):
                    if dest == data:
                        raise OSError("cannot replace test data")
                    replace(src, dest)
                with patch.object(tool.os, "replace", side_effect=fail_at_data):
                    self.assertEqual(quiet(args)[0], 2)
                self.assertEqual((data.read_bytes(), reference.read_bytes()), (self.raw, original_ref))
                self.assertEqual(set(Path(folder).iterdir()), {data, reference})
                with tool.edit_lock():
                    self.assertEqual(quiet(args)[0], 1)
                self.assertEqual((data.read_bytes(), reference.read_bytes()), (self.raw, original_ref))
                self.assertEqual(quiet(args)[0], 0)
                self.assertEqual(quiet(["check"])[0], 0)
                place = next(p for p in json.loads(data.read_bytes())["jurisdictions"] if p["name"] == "Wisconsin")
                matches = [row for row in place["held"] if row["phone"] == args[2]]
                self.assertEqual([row["reason"] for row in matches], [args[3]])
                self.assertNotIn(args[2], reference.read_text(encoding="utf-8").replace("-", ""))
                after = (data.read_bytes(), reference.read_bytes())
                self.assertEqual(quiet(args)[0], 1)
                self.assertEqual((data.read_bytes(), reference.read_bytes()), after)

    def test_malformed_or_ambiguous_input_is_refused_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            data, ref = Path(folder) / "contacts.json", Path(folder) / "ref.md"
            ref.write_bytes(b"original")
            with patch.object(tool, "DATA", data), patch.object(tool, "REFERENCE", ref):
                for raw, code in [(b'{"schema_version":0,"schema_version":1}', 2),
                                  (b'{"schema_version":1,"jurisdictions":"missing"}', 1)]:
                    for cmd in (["write"], ["hold", "Wisconsin", "8003629082", "reason"]):
                        with self.subTest(raw=raw, cmd=cmd):
                            data.write_bytes(raw)
                            self.assertEqual(quiet(cmd)[0], code)
                            self.assertEqual((data.read_bytes(), ref.read_bytes()), (raw, b"original"))


class Instructions(unittest.TestCase):
    def test_the_find_a_lawyer_instructions_match_the_reviewed_block(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        marker = "## Help a person find a lawyer\n"
        self.assertEqual(text.count(marker), 1)
        block = text.split(marker, 1)[1].split("\n## ", 1)[0]
        self.assertEqual(words(block), words(FIND))
        self.assertLess(text.index("## Show the outline"), text.index(marker))
        self.assertLess(text.index(marker), text.index("## What this skill never does"))

    def test_the_instructions_name_the_help_heading_the_reference_shows(self):
        label = "Help with the service"
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        section = place_section(text, "Help a person find a lawyer")
        self.assertIn('"%s"' % label, section)

        reference = REFERENCE.read_text(encoding="utf-8")
        heading = "**%s:**" % label
        places = json.loads(tool.DATA.read_text(encoding="utf-8"))["jurisdictions"]
        for place in places:
            with self.subTest(place=place["name"]):
                lines = place_section(reference, place["name"]).splitlines()
                self.assertEqual(lines.count(heading), int(bool(place["help_lines"])))
        # Count the whole document too, so a heading outside a jurisdiction cannot pass.
        self.assertEqual(reference.splitlines().count(heading),
                         sum(bool(place["help_lines"]) for place in places))

    def test_the_standing_rule_for_referral_contacts_matches_the_reviewed_wording(self):
        rules = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        start = "- **Referral contacts are a narrow exception.**"
        end = "- **Every stated fact carries its source.**"
        self.assertEqual((rules.count(start), rules.count(end)), (1, 1))
        block = start + rules.split(start, 1)[1].split(end, 1)[0]
        self.assertEqual(words(block), words(RULE))
        self.assertIn("uscourts.gov and its subdomains, uscode.house.gov, govinfo.gov and supremecourt.gov",
                      words(rules), "the four hosts still stand for everything else")


if __name__ == "__main__":
    unittest.main()
