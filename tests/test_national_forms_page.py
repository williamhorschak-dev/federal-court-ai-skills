"""Offline checks of the national page, its catalog and the two front-page links.

These tests inspect Markdown source. Check the rendered list, link labels and phone layout
when changing the page. The catalog dates are observations from saved pages.
"""
import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import national_forms_page as tool  # noqa: E402

CATALOG_FILE = ROOT / "skills/federal-civil-filings/references/national-forms.json"
CATALOG = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
PAGE = (ROOT / "docs/NATIONAL-FORMS.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
README = (ROOT / "README.md").read_text(encoding="utf-8")
LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")

OPENING = """# National court forms

Use **Find on page** to search 28 forms by number or title.

- This partial list follows catalog order. It recommends no form.
- It gives no advice about what to file or whether to file.
- It covers no local forms and says nothing about what a court accepts or requires.
- Some entries are court documents. Listing a form does not say who should use it.
- The national skill gives no help with prisoner filings or specialized complaint help for Social Security or habeas matters.
- These links were recorded on the dates shown. The pages may have moved or changed."""

INTRO = """## Individual form pages

Each S-number identifies a saved page. The two dates show when we saved it and the effective date it printed."""

CLOSING = """The [source catalog](../skills/federal-civil-filings/references/national-forms.json) also supplies
the national skill's lookup tool.

General information, not legal advice. William Horschak is not a licensed attorney. Read the
[legal notice](../LEGAL_NOTICE.md).
"""


class PublishedPage(unittest.TestCase):
    def test_the_checked_in_page_passes_the_command_line_check(self):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/national_forms_page.py"), "check"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("No page was opened", done.stdout)
        self.assertEqual(PAGE, tool.render(CATALOG))

    def test_the_complete_document_including_spacing_and_order(self):
        # Keep each entry in place. Removing data lines before comparing the surrounding
        # text would let a blank line split a link from its date or move the whole list.
        index = CATALOG["index"]
        self.assertIsNone(index["date_printed"])
        self.assertEqual(len(CATALOG["forms"]), 28)
        blocks = [OPENING,
                  f"[{index['title']} index at U.S. Courts]({index['url']})\\\n"
                  f"{index['source_id']} | Saved {index['fetched_utc']} (UTC) | No date was recorded for the index as a whole.",
                  INTRO]
        for row in CATALOG["forms"]:
            blocks.append(f"- [{row['form_number']}. {row['title']}]({row['url']})\\\n"
                          f"  {row['source_id']} | Saved {row['fetched_utc']} (UTC) | {row['date_printed']}")
        blocks.append(CLOSING)
        self.assertEqual(PAGE, "\n\n".join(blocks))

    def test_the_index_is_first_and_every_form_link_names_its_number_and_title(self):
        links = LINK.findall(PAGE)
        self.assertEqual(links[0], ("Forms index at U.S. Courts", CATALOG["index"]["url"]))
        self.assertEqual(links[1:-2], [(row["form_number"] + ". " + row["title"], row["url"])
                                       for row in CATALOG["forms"]])
        self.assertEqual(links[-2:], [
            ("source catalog", "../skills/federal-civil-filings/references/national-forms.json"),
            ("legal notice", "../LEGAL_NOTICE.md"),
        ])
        self.assertEqual(len({target for label, target in links}), 31)
        for label, target in links[-2:]:
            self.assertTrue((ROOT / "docs" / target).is_file(), label)
        # A bare www address can become a separate link in GitHub-flavored Markdown.
        plain = LINK.sub(lambda match: match[1], PAGE)
        self.assertNotRegex(plain, r"(?i)www\.|https?://")

        text = " ".join(PAGE.split()).lower()
        for word in ("you should", "you need", "you must", "use this form", "recommended", "required form",
                     "accepted by", "deadline", "file this"):
            with self.subTest(word=word):
                self.assertNotIn(word, text)

    def test_no_skill_points_at_the_public_catalog_page(self):
        for file in (ROOT / "skills").rglob("*"):
            if file.is_file():
                contents = file.read_bytes()
                self.assertNotIn(b"NATIONAL-FORMS", contents, str(file.relative_to(ROOT)))
                self.assertNotIn(b"docs/national-forms.md", contents.lower(), str(file.relative_to(ROOT)))


class CatalogChecks(unittest.TestCase):
    def refuse(self, **values):
        data = copy.deepcopy(CATALOG)
        data["forms"][0].update(values)
        with self.assertRaises(tool.CatalogProblem):
            tool.render(data)

    def test_plain_text_cannot_add_links_or_markup(self):
        for title in ("Complaint | for a Civil Case", "Complaint](https://example.invalid)", "www.example.invalid"):
            with self.subTest(title=title):
                self.refuse(title=title)
        self.refuse(form_number="www.example.invalid")
        self.refuse(date_printed="Details at www.example.invalid")
        self.refuse(date_printed=None)

    def test_only_direct_national_page_addresses(self):
        for addr in ("https://example.invalid/forms-rules/forms/complaint", tool.SITE + "/x/../../y",
                     tool.SITE + "/other?key=1", tool.SITE + "/x#more", tool.SITE + "@example.invalid/x"):
            with self.subTest(address=addr):
                self.refuse(url=addr)
        data = copy.deepcopy(CATALOG)
        data["index"]["url"] += "/other"
        with self.assertRaises(tool.CatalogProblem):
            tool.render(data)

    def test_the_lookup_and_the_page_require_unambiguous_keys(self):
        other = CATALOG["forms"][20]
        for values in ({"title": other["title"]}, {"form_number": "AO 440"}, {"form_number": "AO  440"},
                       {"form_number": "ao 440"}, {"title": "AO 440"}, {"url": other["url"]},
                       {"source_id": other["source_id"]}, {"source_id": CATALOG["index"]["source_id"]}):
            with self.subTest(values=values):
                self.refuse(**values)

    def test_dates_and_source_numbers(self):
        for saved in ("yesterday", "2026-02-31", "20261114", "٢٠٢٦-١١-١٤"):
            with self.subTest(day=saved):
                self.refuse(fetched_utc=saved)
        self.refuse(date_printed="Effective on February 29, 2025")
        self.refuse(source_id="S-000")

    def test_unexpected_fields_or_missing_records(self):
        self.refuse(extra="x")
        for change in ({"forms": []}, {"extra": True}, {"schema_version": True}, {"index": None}):
            with self.subTest(change=change), self.assertRaises(tool.CatalogProblem):
                tool.render({**CATALOG, **change})

    def test_duplicate_json_keys_stop_before_writing(self):
        text = CATALOG_FILE.read_text(encoding="utf-8")
        duplicate = text.replace('"form_number": "AO 440"', '"form_number": "AO 441", "form_number": "AO 440"')
        self.assertNotEqual(duplicate, text)
        with tempfile.TemporaryDirectory() as folder:
            catalog = Path(folder) / "catalog.json"
            catalog.write_text(duplicate, encoding="utf-8")
            page = Path(folder) / "page.md"
            page.write_bytes(b"original")
            with patch.object(tool, "CATALOG", catalog), patch.object(tool, "PAGE", page), patch("sys.stderr"):
                self.assertEqual(tool.main(["write"]), 2)
                self.assertEqual(page.read_bytes(), b"original")

    def test_a_changed_record_changes_the_page(self):
        catalog = copy.deepcopy(CATALOG)
        catalog["forms"][20]["url"] = tool.SITE + "/summons-civil-action"
        self.assertNotEqual(tool.render(catalog), PAGE)


class FrontPage(unittest.TestCase):
    def test_browse_before_python_and_one_exact_example(self):
        section = README.split("\n## Start here\n", 1)[1].split("\n## ", 1)[0]
        before = section.split("**What is covered.**", 1)[0]
        self.assertEqual(before.count("**Looking for a national form?**"), 1)
        sample = before[before.index("**Looking for a national form?**"):]
        example = next(row for row in CATALOG["forms"] if row["form_number"] == "AO 440")
        self.assertEqual(example["fetched_utc"], "2026-11-14")
        self.assertEqual(sample, f"""**Looking for a national form?** [Browse 28 national form pages](docs/NATIONAL-FORMS.md)
by number or title. You can open the links without Python, an AI tool or case details.

For example, [AO 440. {example['title']}]({example['url']})
is the link saved in {example['source_id']} on November 14, 2026 (UTC). The example shows a number lookup.
It makes no recommendation about which form fits a case.

To reproduce that lookup in a downloaded copy with Python 3.10 or later, run this command.
Use `python3` if that is the command on your system.

```sh
python skills/federal-civil-filings/scripts/federal_forms.py --form "AO 440"
```

""")
        self.assertEqual(README.count(example["url"]), 1)
        self.assertIn("[Browse national form pages](docs/NATIONAL-FORMS.md). |", section)

    def test_the_front_page_names_the_maintenance_commands(self):
        here = README.split("\n## What is here\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("the referral contact tool, the national forms page tool,", " ".join(here.split()))
        self.assertIn("`docs/NATIONAL-FORMS.md` lists the 28 national form pages and the national index.", here)
        for cmd in ("write", "check"):
            self.assertIn("`python scripts/national_forms_page.py " + cmd + "`", here)


if __name__ == "__main__":
    unittest.main()
