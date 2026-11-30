"""Check the side-by-side inventory of the two districts' complaint packages.

These tests check the inventory's structure, its ties to the source register and a few recorded
differences. They do not open either PDF, so they cannot confirm that a quoted fragment, a blank
or a field count matches a page. They do not establish what either court requires.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUS = "proposal only; maintainer adoption required; not attorney-reviewed"
SIDES = (("eastern", "S-71", "E.D. Wis."), ("western", "S-72", "W.D. Wis."))
FORM_PARTS = [
    "Heading",
    "Court name",
    "Caption",
    "A. Parties, item 1 (plaintiff)",
    "A. Parties, item 2 (defendant)",
    "B. Statement of claim",
    "C. Jurisdiction",
    "D. Relief wanted",
    "E. Jury demand",
    "Declaration above the signature",
    "Date line",
    "Signature and contact details",
    "Fee choice at the foot of the form",
]
FORM_PAGES = {"eastern": [6, 7, 8, 9, 10], "western": [14, 15, 16, 17, 18]}
S130_NOTE = ("Separately listed Western fee application. The register counts one fallback PDF page and records a "
             "later display of three XFA form pages. The fee request in S-72 occupies PDF pp. 19 to 22. Their contents "
             "were not compared for this inventory.")
RELATED = {"S-151", "S-148", "S-154", "S-76", "S-51", "S-130", "S-127", "S-37", "S-52"}
REVIEWED_HASHES = {
    "S-71": "1e275b84ec694a277873f3e5eac561ca866ee493abbb0931d221f665302b2d48",
    "S-72": "0f940ecd31306bf389b793d853f585178e6835772f74c52df7dd5bd9f5d9d2d3",
}


class ComplaintPackagesInventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "docs" / "complaint-packages-inventory.json").read_bytes()
        cls.text = cls.raw.decode("ascii")
        cls.inventory = json.loads(cls.text)
        register = json.loads((ROOT / "docs" / "federal-sources.json").read_text(encoding="utf-8"))
        cls.by_id = {row["id"]: row for row in register["sources"]}
        cls.guide = " ".join((ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())
        cls.pages = {name: cls.by_id[source_id]["pages"] for name, source_id, _ in SIDES}

    def compared_rows(self):
        for group, key in (("complaint_form", "part"), ("guide_differences", "topic"), ("fee_request_points", "point")):
            for row in self.inventory[group]:
                yield group, row[key], row

    def test_the_file_is_marked_as_a_proposal_and_named_in_the_guide(self):
        self.assertEqual(self.inventory["schema_version"], 1)
        self.assertEqual(self.inventory["status"], STATUS)
        self.assertEqual(self.inventory["recorded_on"], "2026-11-15")
        self.assertIn("`docs/complaint-packages-inventory.json`", self.guide)
        self.assertIn("It selects no court, form, claim or answer for anyone.", self.inventory["purpose"])
        self.assertIn("No maintainer reading is recorded.", self.inventory["viewing"])

    def test_ascii_file_and_decoded_transcription_characters(self):
        self.assertTrue(self.raw.endswith(b"}\n"))
        self.assertNotIn(b"\r", self.raw)
        decoded = json.dumps(self.inventory, ensure_ascii=False)
        self.assertEqual(decoded.count("§"), 4)
        self.assertTrue(decoded.replace("§", "").isascii())

    def test_each_package_repeats_its_register_record(self):
        for name, source_id, issuer in SIDES:
            package = self.inventory["packages"][name]
            record = self.by_id[source_id]
            self.assertEqual((package["source_id"], package["issuer"]), (source_id, issuer))
            self.assertEqual(record["issuer"], issuer)
            self.assertEqual(package["sha256"], REVIEWED_HASHES[source_id])
            for field in ("pages", "bytes", "sha256", "retrieved_at_utc", "date_printed"):
                self.assertEqual(package[field], record[field], (source_id, field))
            self.assertEqual(record["format"], "pdf")
            self.assertEqual(record["recheck_trigger"], "The response hash changes.")
        self.assertEqual(self.by_id["S-71"]["title_source"], "face")
        self.assertEqual(self.by_id["S-72"]["title_source"], "link_label")
        self.assertIn("SHA-256 for S-71 or S-72 changes", self.inventory["recheck_trigger"])

    def test_the_components_cover_every_page_of_each_file_once(self):
        for name, _, _ in SIDES:
            covered = []
            for row in self.inventory["components"]:
                if row[name] is not None:
                    self.assertTrue(row[name]["pages"] and row[name]["marks"], row["component"])
                    covered.extend(row[name]["pages"])
                    for mark in row[name]["marks"]:
                        self.assertIn(mark["page"], row[name]["pages"], row["component"])
            self.assertEqual(sorted(covered), list(range(1, self.pages[name] + 1)), name)
        by_name = {row["component"]: row for row in self.inventory["components"]}
        self.assertEqual(by_name["Complaint form"]["eastern"]["pages"], FORM_PAGES["eastern"])
        self.assertEqual(by_name["Complaint form"]["western"]["pages"], FORM_PAGES["western"])
        self.assertIsNone(by_name["Registration and consent to receive notices of electronic filing"]["western"])
        self.assertIsNone(by_name["Notice to self-represented parties"]["eastern"])
        self.assertIsNone(by_name["Filing checklist"]["eastern"])
        checklist = by_name["Filing checklist"]["western"]
        self.assertIn("initials only", checklist["note"])
        self.assertIn("leave a surname visible", checklist["note"])

    def test_every_compared_row_has_both_sides_with_pages_inside_its_file(self):
        rows = list(self.compared_rows())
        self.assertEqual(len(rows), 13 + 12 + 4)
        for group, label, row in rows:
            self.assertTrue(row["difference"].strip(), (group, label))
            for name, source_id, _ in SIDES:
                entry = row[name]
                self.assertEqual(entry["source_id"], source_id, (group, label))
                self.assertTrue(entry["printed"] or "absent" in entry, (group, label, name))
                self.assertIn("blanks", entry, (group, label, name))
                self.assertIsInstance(entry["blanks"], list, (group, label, name))
                self.assertEqual(entry["pages"], sorted(set(entry["pages"])), (group, label, name))
                for page in entry["pages"]:
                    self.assertIs(type(page), int, (group, label, name))
                    self.assertTrue(1 <= page <= self.pages[name], (group, label, name, page))
                for item in entry["printed"]:
                    self.assertIn(item["page"], entry["pages"], (group, label, name))
                    self.assertEqual(item["text"], " ".join(item["text"].split()), (group, label, name))
                    self.assertTrue(item["text"], (group, label, name))
                if "absent" in entry:
                    self.assertTrue(entry["absent"]["phrase"].strip() and entry["absent"]["note"].strip())
                    self.assertTrue(entry["absent"]["pages_searched"], (group, label, name))
                    for page in entry["absent"]["pages_searched"]:
                        self.assertTrue(1 <= page <= self.pages[name], (group, label, name, page))

    def test_the_complaint_form_rows_stay_on_the_form_pages_in_order(self):
        rows = self.inventory["complaint_form"]
        self.assertEqual([row["part"] for row in rows], FORM_PARTS)
        for row in rows:
            for name, _, _ in SIDES:
                self.assertLessEqual(set(row[name]["pages"]), set(FORM_PAGES[name]), row["part"])
                if "absent" in row[name]:
                    self.assertLessEqual(set(row[name]["absent"]["pages_searched"]), set(FORM_PAGES[name]), row["part"])

    def test_the_recorded_differences_between_the_two_forms(self):
        rows = {row["part"]: row for row in self.inventory["complaint_form"]}
        court = rows["Court name"]
        self.assertEqual(court["eastern"]["blanks"], [])
        self.assertIn({"page": 6, "text": "EASTERN DISTRICT OF WISCONSIN"}, court["eastern"]["printed"])
        self.assertEqual(court["western"]["blanks"], ["one blank after FOR THE", "one blank after DISTRICT OF"])
        declaration = rows["Declaration above the signature"]
        self.assertEqual(declaration["eastern"]["printed"],
                         [{"page": 10, "text": "I declare under penalty of perjury that the foregoing is true and correct."}])
        self.assertEqual(declaration["western"]["printed"], [])
        self.assertEqual((declaration["western"]["absent"]["phrase"], declaration["western"]["absent"]["pages_searched"]),
                         ("perjury", FORM_PAGES["western"]))
        jury = rows["E. Jury demand"]
        self.assertEqual([item["text"] for item in jury["eastern"]["printed"]],
                         ["JURY DEMAND", "I want a jury to hear my case.", "- YES", "- NO"])
        self.assertEqual([item["text"] for item in jury["western"]["printed"]],
                         ["JURY DEMAND", "Jury Demand - I want a jury to hear my case", "OR",
                          "Court Trial - I want a judge to hear my case"])
        self.assertEqual(rows["C. Jurisdiction"]["eastern"]["printed"],
                         [dict(item, page=9) for item in rows["C. Jurisdiction"]["western"]["printed"]])
        self.assertIn("28 U.S.C. § 1331.", rows["C. Jurisdiction"]["eastern"]["printed"][1]["text"])
        claim, relief = rows["B. Statement of claim"], rows["D. Relief wanted"]
        self.assertTrue(relief["western"]["printed"][1]["text"].endswith("or stop doing something."))
        self.assertEqual((relief["eastern"]["pages"], relief["western"]["pages"]), ([9], [17]))
        for name, _, _ in SIDES:
            self.assertEqual(rows["Date line"][name]["blanks"],
                             ['one blank before "day of"', 'one blank after "day of"', 'one blank after "20"'])
        fee_points = {row["point"]: row for row in self.inventory["fee_request_points"]}
        for signature in (rows["Signature and contact details"], fee_points["Declaration and signature"]):
            self.assertNotIn("SIGN", [item["text"] for item in signature["western"]["printed"]])
        for name, _, _ in SIDES:
            choices = rows["Fee choice at the foot of the form"][name]["printed"][1:]
            self.assertEqual([item["text"].split()[:2] for item in choices], [["I", "DO"], ["I", "DO"]])
            self.assertTrue(choices[1]["text"].startswith("I DO NOT "))
            self.assertIn("28 U.S.C. § 1915", choices[1]["text"])
        self.assertEqual((claim["eastern"]["ruled_lines"], claim["western"]["ruled_lines"]), (30, 29))
        self.assertEqual((relief["eastern"]["ruled_lines"], relief["western"]["ruled_lines"]), (12, 10))
        for name, expected in (("eastern", [10, 20]), ("western", [9, 20])):
            self.assertEqual([int(blank.split()[0]) for blank in claim[name]["blanks"]], expected)
        for row in (claim, relief):
            for name, _, _ in SIDES:
                counted = sum(int(re.match(r"(\d+) ruled lines", blank).group(1)) for blank in row[name]["blanks"])
                self.assertEqual(counted, row[name]["ruled_lines"], (row["part"], name))

    def test_the_field_counts_add_up(self):
        fields = self.inventory["form_fields"]
        self.assertRegex(fields["tool"], r"^PyMuPDF \d+\.\d+")
        self.assertIn("No field was filled in or tested in a PDF reader", fields["note"])
        by_page = {
            "eastern": [(10, 0, 0), (13, 0, 0), (20, 0, 0), (13, 2, 0), (7, 4, 0)],
            "western": [(10, 0, 0), (13, 0, 0), (20, 0, 0), (11, 2, 0), (7, 4, 1)],
        }
        for name, source_id, _ in SIDES:
            block = fields[name]
            self.assertEqual(block["source_id"], source_id)
            self.assertEqual([entry["page"] for entry in block["by_page"]], FORM_PAGES[name])
            self.assertEqual([(row["text"], row["choice"], row["signature"]) for row in block["by_page"]],
                             by_page[name], name)
            total = sum(entry["text"] + entry["choice"] + entry["signature"] for entry in block["by_page"])
            self.assertEqual(total, block["total"], name)
        self.assertEqual((fields["eastern"]["total"], fields["western"]["total"]), (69, 68))
        self.assertEqual(sum(entry["signature"] for entry in fields["eastern"]["by_page"]), 0)
        self.assertEqual(sum(entry["signature"] for entry in fields["western"]["by_page"]), 1)
        self.assertEqual([row["about"] for row in fields["observations"]],
                         ["Choice fields", "Signature line", "Case number line", "Field names"])

    def test_the_guide_rows_point_inside_each_file(self):
        self.assertEqual(len(self.inventory["guide_parts"]), 9)
        for row in self.inventory["guide_parts"]:
            for name, _, _ in SIDES:
                self.assertTrue(row[name], row["topic"])
                for item in row[name]:
                    self.assertTrue(1 <= item["page"] <= self.pages[name], row["topic"])
        topics = {row["topic"]: row for row in self.inventory["guide_differences"]}
        self.assertEqual(len(topics), len(self.inventory["guide_differences"]))
        welcome = topics["Welcome line"]
        self.assertEqual(welcome["difference"], "Singular in the Eastern guide, plural in the Western.")
        self.assertEqual(welcome["eastern"]["printed"], [{"page": 1, "text": "Welcome to the federal district court."}])
        self.assertEqual(welcome["western"]["printed"], [{"page": 5, "text": "Welcome to the federal district courts."}])
        note = topics["Paragraph on documents created with AI tools"]
        self.assertEqual(note["eastern"]["pages"], [5])
        self.assertEqual((note["western"]["absent"]["phrase"], note["western"]["absent"]["pages_searched"]),
                         ("artificial intelligence", list(range(1, 25))))
        self.assertIn("shows nothing about other Western District materials or orders", note["western"]["absent"]["note"])
        for absence in self.inventory["component_absences"]:
            name = {"S-71": "eastern", "S-72": "western"}[absence["source_id"]]
            self.assertEqual(absence["pages_searched"], list(range(1, self.pages[name] + 1)))

    def test_dollar_sign_amounts_and_formatted_us_phone_numbers_are_omitted(self):
        decoded = json.dumps(self.inventory, ensure_ascii=False)
        self.assertNotRegex(decoded, r"\$\s*\d")
        self.assertNotRegex(decoded, r"(?<!\d)(?:\(\d{3}\)\s*|\d{3}[ .-])\d{3}[ .-]\d{4}(?!\d)")
        self.assertIn("Any fee amount, court address or telephone number.", self.inventory["not_established"])
        self.assertIn("It states no fee amount, court address or telephone number.", self.guide)

    def test_the_related_records_carry_the_register_reading_extent(self):
        related = self.inventory["related_records_not_compared"]
        self.assertCountEqual([row["source_id"] for row in related], RELATED)
        for row in related:
            record = self.by_id[row["source_id"]]
            self.assertEqual((row["issuer"], row["read_extent"]), (record["issuer"], record["read_extent"]))
            self.assertTrue(row["note"].strip())
        self.assertEqual(self.inventory["not_established"][1],
                         "What either court requires. A printed prompt, box, label or example is recorded as printed.")
        self.assertEqual(self.inventory["not_established"][2], "Which court or which form fits any person's matter.")

    def test_the_western_fee_application_note_follows_the_register(self):
        (row,) = [row for row in self.inventory["related_records_not_compared"] if row["source_id"] == "S-130"]
        self.assertEqual(row["note"], S130_NOTE)
        record = self.by_id["S-130"]
        # The note's two counts are the register's: the saved file's page count and the later display.
        self.assertEqual((record["pages"], record["read_extent"]), (1, "not_read"))
        self.assertIn("three XFA pages", record["note"])
        (request,) = [row for row in self.inventory["components"]
                      if row["component"] == "Request to proceed without prepaying the filing fee"]
        self.assertEqual(request["western"]["pages"], [19, 20, 21, 22])


if __name__ == "__main__":
    unittest.main()
