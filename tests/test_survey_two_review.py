"""Regression checks from the second review of the second survey's records (findings F4-01 to F4-04)."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import federal_sources as fs  # noqa: E402


class SecondSurveyReview(unittest.TestCase):
    def setUp(self):
        self.register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))
        self.rows = {row["id"]: row for row in self.register["sources"]}

    def test_the_judges_page_links_twelve_named_profiles(self):  # F4-01
        self.assertIn("12 named judge profiles", self.rows["S-140"]["note"])
        self.assertNotIn("15", self.rows["S-140"]["note"])

    def test_the_dynamic_forms_carry_face_titles_from_the_later_inspection(self):  # F4-02
        for key, title, extent in (
            ("S-127", "New Case Party Information", "one XFA page"),
            ("S-130", "Non-Prisoner Application to Proceed Without Prepaying Fees or Costs", "three XFA pages"),
        ):
            with self.subTest(key=key):
                row = self.rows[key]
                self.assertEqual((row["title_source"], row["title"]), ("face", title))
                # The original survey did not read them, and the saved file has one conventional page.
                self.assertEqual((row["read_extent"], row["pages"], row["date_kind"]), ("not_read", 1, "none_printed"))
                self.assertIn(extent, row["note"])
                self.assertIn("second reviewer", row["note"])

    def test_the_address_behind_an_unreadable_robots_file_is_listed_as_not_reached(self):  # F4-03
        missed = [row for row in self.register["not_reached"] if row["reason"] == "robots_unavailable"]
        self.assertEqual(len(missed), 1)
        self.assertIn("/link/uscode/28/1915?", missed[0]["url"])
        self.assertNotIn(missed[0]["url"], {row["url"] for row in self.register["sources"]})
        self.assertEqual(fs.validate(self.register), [])

    def test_the_method_says_what_each_clock_showed(self):  # F4-04
        self.assertIn("monotonic clock", self.register["method"])
        self.assertIn("Five UTC intervals", self.register["method"])
        self.assertNotIn("shows no gap shorter than the host required", self.register["method"])

    def test_no_proposal_tag_is_stored_in_a_record(self):
        text = fs.REGISTER.read_text(encoding="utf-8")
        self.assertNotIn("proposal only", text)
        self.assertNotIn("maintainer adoption required", text)


class SecondSurveyPhaseTwo(unittest.TestCase):
    def setUp(self):
        self.register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))

    def test_each_profile_the_judges_page_links_has_its_own_record(self):
        profiles = [row for row in self.register["sources"]
                    if row["url"].startswith("https://www.wied.uscourts.gov/judges/")]
        # The 12 profiles the saved judges page links, in its order (second review, F5-04).
        slugs = ("brett-h-ludwig", "jp-stadtmueller", "lynn-adelman", "pamela-pepper", "byron-b-conway",
                 "william-c-griesbach", "nancy-joseph", "william-e-duffin", "stephen-c-dries", "tiffany-e-woelfel",
                 "aaron-e-goodstein", "william-e-callahan")
        base = "https://www.wied.uscourts.gov/judges/"
        self.assertEqual({row["id"]: row["url"] for row in profiles},
                         {"S-%d" % number: base + slug for number, slug in enumerate(slugs, 162)})
        for row in profiles:
            with self.subTest(row=row["id"]):
                self.assertEqual((row["title_source"], row["date_kind"], row["read_extent"]),
                                 ("face", "none_printed", "date_only"))
                self.assertIn("S-140", row["note"])

    def test_section_1915_is_recorded_and_its_earlier_miss_is_kept(self):
        rows = [row for row in self.register["sources"] if "sec1915" in row["url"]]
        self.assertEqual(len(rows), 1)
        section = rows[0]
        # The address the saved redirect response gave and the next request fetched (second review, R5-01).
        self.assertEqual(section["url"],
                         "https://www.govinfo.gov/content/pkg/USCODE-2024-title28/html/"
                         "USCODE-2024-title28-partV-chap123-sec1915.htm")
        self.assertEqual((section["id"], section["title_source"], section["date_kind"], section["read_extent"]),
                         ("S-161", "face", "edition", "date_only"))
        self.assertEqual((section["issuer"], section["date_printed"]), ("U.S. Code (GPO)", "United States Code, 2024 Edition"))
        self.assertTrue(any("/link/uscode/28/1915?" in row["url"] and row["reason"] == "robots_unavailable"
                            for row in self.register["not_reached"]))

    def test_the_earlier_miss_points_to_the_record_that_later_reached_the_section(self):
        missed = [row for row in self.register["not_reached"] if "/link/uscode/28/1915?" in row["url"]]
        self.assertEqual(len(missed), 1)
        self.assertEqual(missed[0]["reason"], "robots_unavailable")
        self.assertIn("It did not request this address.", missed[0]["note"])
        self.assertIn("later run", missed[0]["note"])
        self.assertIn("S-161", missed[0]["note"])

    def test_profiles_that_print_instructions_say_so_and_still_record_no_page_date(self):
        rows = {row["id"]: row for row in self.register["sources"]}
        expected = {
            "S-163": ("prints instructions", "effective date of June 1, 2022", "No date for the page"),
            "S-164": ("prints instructions", "April 6, 2022", "ceased to apply", "No date for the page"),
            "S-170": ("prints instructions", "mailbox"),
        }
        for key, facts in expected.items():
            with self.subTest(row=key):
                row = rows[key]
                self.assertIsNone(row["date_printed"])
                self.assertEqual((row["date_kind"], row["read_extent"]), ("none_printed", "date_only"))
                self.assertNotIn("in passing", row["note"])
                for fact in facts:
                    self.assertIn(fact, row["note"])

    def test_the_guide_says_what_a_profile_file_count_covers(self):
        guide = " ".join((ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())
        for phrase in ("S-162 to S-173", "individual profile content", "exclude shared site navigation",
                       "can still print instructions in its own text"):
            self.assertIn(phrase, guide)

    def test_the_method_fits_the_register_limit_and_names_both_runs(self):
        self.assertLessEqual(len(self.register["method"]), 1000)
        self.assertIn("S-82 to S-160", self.register["method"])
        self.assertIn("S-161", self.register["method"])


class SecondSurveyPhaseThree(unittest.TestCase):
    """The files the judge profiles link, and the profiles' notes that point to them."""

    def setUp(self):
        self.register = json.loads(fs.REGISTER.read_text(encoding="utf-8"))
        self.by_id = {row["id"]: row for row in self.register["sources"]}
        self.profiles = [row for row in self.register["sources"]
                         if row["url"].startswith("https://www.wied.uscourts.gov/judges/")]
        self.files = [self.by_id["S-%d" % number] for number in range(174, 185)]

    @staticmethod
    def ids(text):
        """Record ids a note names, with 'S-174 to S-176' expanded."""
        found = set()
        for first, last in re.findall(r"\bS-(\d+) to S-(\d+)\b", text):
            found.update("S-%d" % number for number in range(int(first), int(last) + 1))
        found.update("S-" + number for number in re.findall(r"\bS-(\d+)\b", text))
        return found

    def test_each_linked_file_is_a_face_only_record_that_names_its_profile(self):
        # Address and linking profiles for each file, as read from the saved profile pages (second review, F6-04).
        base = "https://www.wied.uscourts.gov/sites/wied/files/documents/"
        expected = {
            "S-174": ("Public%20Procedures%20Final%20v4.pdf", {"S-162"}),
            "S-175": ("Judge%20Ludwig%27s%20Form%20Civil%20Scheduling%20Order.pdf", {"S-162"}),
            "S-176": ("Judge%20Ludwig%27s%20Form%20Civil%20Scheduling%20Order%20FLSA%20and%20Rule%2023%20Class%20Action%20Cas.pdf",
                      {"S-162"}),
            "S-177": ("Tips%20for%20Parties%20Practicing%20Before%20Judge%20Pepper%20%28revised%20September%2029%2C%202025%29.pdf",
                      {"S-165"}),
            "S-178": ("criminal_script_11-01-2019.pdf", {"S-165"}),
            "S-179": ("Notice_for%20in-person%20criminal%20hearings.pdf", {"S-165"}),
            "S-180": ("In%20Person%20Hearing.pdf", {"S-165"}),
            "S-181": ("Trial%20Planning%20for%20lawyers.pdf", {"S-165", "S-168"}),
            "S-182": ("judges/Information%20for%20Parties%20Practicing%20Before%20Judge%20Conway.pdf", {"S-166"}),
            "S-183": ("Preferred%20Procedures%20and%20General%20Information%20-%20June%202025.pdf", {"S-167"}),
            "S-184": ("Information%20for%20Parties%20Practicing%20Before-Judge%20Duffin.pdf", {"S-169"}),
        }
        self.assertEqual(len({row["url"] for row in self.files}), 11)
        for row in self.files:
            with self.subTest(row=row["id"]):
                path, parents = expected[row["id"]]
                self.assertEqual(row["url"], base + path)
                self.assertEqual(row["title_source"], "link_label" if row["id"] in {"S-175", "S-176"} else "face")
                self.assertEqual((row["format"], row["read_extent"], row["issuer"]), ("pdf", "date_only", "E.D. Wis."))
                self.assertTrue(row["note"].startswith("Linked from the judge profile"))
                self.assertEqual(self.ids(row["note"]), parents)

    def test_file_notes_record_visible_marks_and_placeholders(self):
        for file_id in ("S-175", "S-176"):
            self.assertIn("printed in brackets", self.by_id[file_id]["note"])
        self.assertIn("Each of the 26 pages bears a diagonal DRAFT watermark", self.by_id["S-178"]["note"])
        self.assertIn("text layer does not carry", self.by_id["S-178"]["note"])
        self.assertEqual(self.by_id["S-178"]["pages"], 26)
        self.assertIn("United States as plaintiff", self.by_id["S-180"]["note"])
        self.assertIn("foot of all five pages", self.by_id["S-183"]["note"])
        self.assertEqual(self.by_id["S-183"]["pages"], 5)

    def test_each_trigger_names_the_manual_profile_link_check(self):
        for row in self.files:
            with self.subTest(row=row["id"]):
                self.assertIn("The checker reports a changed file hash", row["recheck_trigger"])
                self.assertIn("a reviewer finds", row["recheck_trigger"])
                self.assertIn("removed or changed its link", row["recheck_trigger"])

    def test_ascii_titles_follow_the_documented_apostrophe_convention(self):
        guide = " ".join((ROOT / "docs" / "SOURCE-MAINTENANCE.md").read_text(encoding="utf-8").split())
        self.assertIn("typographic apostrophes in titles as straight apostrophes", guide)
        self.assertEqual(self.by_id["S-174"]["title"], "Judge Ludwig's General Procedures")

    def test_the_standing_rules_require_looking_at_every_pdf_page(self):
        rules = " ".join((ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
        self.assertIn("Render every page of a PDF and look at it before recording what its face shows", rules)

    def test_profile_notes_and_file_notes_agree_in_both_directions(self):
        file_ids = {row["id"] for row in self.files}
        links = 0
        for profile in self.profiles:
            with self.subTest(profile=profile["id"]):
                self.assertNotIn("not requested", profile["note"])
                named = self.ids(profile["note"]) - {"S-140"}
                counted = re.search(r"It links (\d+) files?, recorded as ", profile["note"])
                if counted is None:
                    self.assertIn("It links no files.", profile["note"])
                    self.assertEqual(named, set())
                    continue
                self.assertEqual(int(counted.group(1)), len(named))
                self.assertLessEqual(named, file_ids)
                for file_id in named:
                    self.assertIn(profile["id"], self.ids(self.by_id[file_id]["note"]))
                links += len(named)
        self.assertEqual(links, 12)  # 12 links to 11 files: two profiles link S-181
        for row in self.files:
            for profile_id in self.ids(row["note"]):
                self.assertIn(row["id"], self.ids(self.by_id[profile_id]["note"]))

    def test_a_printed_date_is_recorded_only_where_the_face_prints_one(self):
        dated = {row["id"]: (row["date_printed"], row["date_kind"]) for row in self.files if row["date_printed"]}
        self.assertEqual(dated, {
            "S-177": ("as of September 29, 2025", "edition"),
            "S-181": ("As of September 2, 2020", "edition"),
            "S-183": ("Rev. July 2025", "revision"),
            "S-184": ("As of August 5, 2026", "edition"),
        })
        for row in self.files:
            if row["id"] not in dated:
                self.assertEqual(row["date_kind"], "none_printed", row["id"])


if __name__ == "__main__":
    unittest.main()
