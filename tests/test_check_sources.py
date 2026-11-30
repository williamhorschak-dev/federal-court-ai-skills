"""The source checker: it reads robots files itself, paces by them from the first request, and records hashes.

No test opens a network connection. A fake network advances a fake clock.
"""
import contextlib
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_sources as cs  # noqa: E402

from test_federal_sources import synthetic_register  # noqa: E402

COURT = "www.example.uscourts.gov"
GPO = "www.govinfo.gov"

# The shape that defeated the first survey: the delay comes after blank lines, below the rules.
DELAY_AFTER_BLANK_LINES = """# robots.txt for a test host

User-agent: *
Disallow:/assets/
Disallow:/forms/
Allow:/assets/xml_data/SiteMap_Links.xml



Crawl-delay: 10
Sitemap: https://www.example.uscourts.gov/sitemap
"""

RULES_PDF = b"%PDF-1.4 synthetic local rules"
SECTION = (b'<html><body><form><input type="hidden" name="form_build_id" value="form-AAA"></form>'
           b"<p>Synthetic section &amp; text.</p></body></html>")
HTML = {"Content-Type": "text/html; charset=utf-8"}


def sha(body):
    return hashlib.sha256(body).hexdigest()


class FakeNet:
    """Each fetch takes `latency` seconds of fake time. A page is (status, body) or (status, body, headers)."""

    def __init__(self, pages, latency=0.4):
        self.pages, self.latency, self.now, self.calls = dict(pages), latency, 100.0, []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        assert seconds >= 0
        self.now += seconds

    def wall(self):
        return datetime(2026, 11, 14, tzinfo=timezone.utc) + timedelta(seconds=self.now)

    def fetch(self, url):
        self.calls.append((self.now, url))
        self.now += self.latency
        page = self.pages.get(url, (404, b"not found"))
        if isinstance(page, list):
            page = page.pop(0) if len(page) > 1 else page[0]
        status, body = page[0], page[1]
        headers = page[2] if len(page) > 2 else {}
        return cs.Response(status, headers, body, None if status is not None else "TimeoutError: timed out")

    def session(self, save_dir=None):
        return cs.Session(fetch=self.fetch, clock=self.clock, sleep=self.sleep, wall=self.wall, save_dir=save_dir)

    def urls(self):
        return [url for _, url in self.calls]


def standard_pages():
    return {
        f"https://{COURT}/robots.txt": (200, DELAY_AFTER_BLANK_LINES.encode()),
        f"https://{COURT}/rules.pdf": (200, RULES_PDF),
        f"https://{GPO}/robots.txt": (404, b"no robots here"),
        f"https://{GPO}/content/example.htm": (200, SECTION, HTML),
    }


def register():
    data = synthetic_register()
    data["sources"][0].update(sha256=sha(RULES_PDF), bytes=len(RULES_PDF))
    data["sources"][1].update(sha256=sha(SECTION), bytes=len(SECTION), text_sha256=cs.visible_text_sha256(SECTION))
    return data


def run_check(net, data=None, save_dir=None):
    with tempfile.TemporaryDirectory() as folder:
        report_path = Path(folder) / "report.json"
        code, report = cs.check(data or register(), report_path, net.session(save_dir))
        return code, report, json.loads(report_path.read_text(encoding="utf-8"))


class RobotsParser(unittest.TestCase):
    def test_a_delay_after_blank_lines_is_read(self):
        robots = cs.parse_robots(DELAY_AFTER_BLANK_LINES)
        self.assertEqual(robots.delay, 10.0)

    def test_a_delay_outside_every_group_applies(self):
        self.assertEqual(cs.parse_robots("Crawl-delay: 7\nUser-agent: *\nDisallow: /x/\n").delay, 7.0)
        self.assertEqual(cs.parse_robots("User-agent: otherbot\nDisallow: /\n\nCrawl-delay: 4\n").delay, None)

    def test_the_longest_delay_that_applies_is_used(self):
        text = "User-agent: *\nCrawl-delay: 5\n\nUser-agent: federal-court-ai-skills-source-check\nCrawl-delay: 12\n"
        self.assertEqual(cs.parse_robots(text).delay, 12.0)
        self.assertEqual(cs.parse_robots("User-agent: *\nDisallow:\n").delay, None)

    def test_a_delay_that_cannot_be_used_is_an_error_not_a_guess(self):
        for value in ("soon", "-1", "nan", "inf", "", "10 seconds", "121"):
            with self.subTest(value=value):
                with self.assertRaises(cs.RobotsError):
                    cs.parse_robots(f"User-agent: *\nCrawl-delay: {value}\n")

    def test_rules_without_a_space_after_the_colon_and_with_comments(self):
        robots = cs.parse_robots(DELAY_AFTER_BLANK_LINES)
        self.assertFalse(robots.allows("/assets/pdf/rules.pdf"))
        self.assertFalse(robots.allows("/forms/form.pdf"))
        self.assertTrue(robots.allows("/assets/xml_data/SiteMap_Links.xml"))
        self.assertTrue(robots.allows("/pages/LandingPage.php?page=rules"))
        self.assertTrue(robots.allows("/"))
        commented = cs.parse_robots("User-agent: * # everyone\nDisallow: /private/ # keep out\n")
        self.assertFalse(commented.allows("/private/a"))

    def test_wildcards_end_anchors_and_groups_for_other_agents(self):
        robots = cs.parse_robots("User-agent: *\nDisallow: /*.docx$\nDisallow: /search\nAllow: /search/help\n")
        self.assertFalse(robots.allows("/a/b.docx"))
        self.assertTrue(robots.allows("/a/b.docx?download=1"))
        self.assertFalse(robots.allows("/search?q=x"))
        self.assertTrue(robots.allows("/search/help"))
        other = cs.parse_robots("User-agent: Slurp\nDisallow: /\n")
        self.assertTrue(other.allows("/anything"))
        self.assertEqual(other.delay, None)

    def test_two_agent_lines_share_one_group(self):
        robots = cs.parse_robots("User-agent: otherbot\nUser-agent: *\nDisallow: /x/\nCrawl-delay: 3\n")
        self.assertFalse(robots.allows("/x/1"))
        self.assertEqual(robots.delay, 3.0)


class Pacing(unittest.TestCase):
    def test_the_robots_file_is_requested_first_on_every_host(self):
        net = FakeNet(standard_pages())
        run_check(net)
        first = {}
        for url in net.urls():
            first.setdefault(url.split("/")[2], url)
        self.assertEqual(first, {COURT: f"https://{COURT}/robots.txt", GPO: f"https://{GPO}/robots.txt"})

    def test_the_first_request_after_robots_waits_out_the_published_delay(self):
        net = FakeNet(standard_pages())
        code, report, _ = run_check(net)
        log = [entry for entry in report["requests"] if entry["host"] == COURT]
        self.assertEqual([entry["kind"] for entry in log], ["robots", "source"])
        self.assertGreaterEqual(log[1]["start_s"] - log[0]["end_s"], 10.0)
        self.assertEqual(report["hosts"][COURT]["crawl_delay_seconds"], 10.0)
        self.assertEqual(report["hosts"][COURT]["gap_seconds"], 10.0)
        self.assertEqual(report["pacing_problems"], [])
        self.assertEqual(code, 0)

    def test_every_later_request_on_the_host_waits_too(self):
        pages = standard_pages()
        data = register()
        for number in (3, 4, 5):
            body = f"page {number}".encode()
            url = f"https://{COURT}/page{number}.html"
            pages[url] = (200, body)
            data["sources"].append(dict(data["sources"][0], id=f"S-0{number}", url=url, format="html", pages=None,
                                        sha256=sha(body), bytes=len(body)))
        net = FakeNet(pages, latency=1.7)
        code, report, _ = run_check(net, data)
        log = [entry for entry in report["requests"] if entry["host"] == COURT]
        self.assertEqual(len(log), 5)
        for before, after in zip(log, log[1:]):
            self.assertGreaterEqual(after["start_s"] - before["end_s"], 10.0)
        self.assertEqual(code, 0)

    def test_a_host_with_no_robots_file_gets_the_minimum_gap(self):
        net = FakeNet(standard_pages())
        _, report, _ = run_check(net)
        log = [entry for entry in report["requests"] if entry["host"] == GPO]
        self.assertGreaterEqual(log[1]["start_s"] - log[0]["end_s"], cs.MIN_GAP)
        self.assertLess(log[1]["start_s"] - log[0]["end_s"], 10.0)
        self.assertEqual(report["hosts"][GPO]["robots_state"], "none")
        self.assertEqual(report["hosts"][GPO]["gap_seconds"], cs.MIN_GAP)

    def test_a_retry_is_paced_like_any_other_request(self):
        pages = standard_pages()
        pages[f"https://{COURT}/rules.pdf"] = [(503, b"busy"), (200, RULES_PDF)]
        net = FakeNet(pages)
        code, report, _ = run_check(net)
        log = [entry for entry in report["requests"] if entry["host"] == COURT]
        self.assertEqual([entry["kind"] for entry in log], ["robots", "source", "source_retry"])
        self.assertGreaterEqual(log[2]["start_s"] - log[1]["end_s"], 10.0)
        self.assertEqual(code, 0)

    def test_the_audit_catches_a_gap_that_is_too_short(self):
        net = FakeNet(standard_pages())
        _, report, _ = run_check(net)
        session = net.session()
        session.host(COURT).gap = 10.0
        log = [dict(entry) for entry in report["requests"] if entry["host"] == COURT]
        log[1]["start_s"] = log[0]["end_s"] + 3.0
        problems = cs.audit_pacing(log, session.hosts)
        self.assertEqual(len(problems), 1)
        self.assertIn("3.000 s after the previous response; 10 s required", problems[0])

    def test_a_run_whose_pacing_fails_exits_one_even_when_every_hash_matches(self):
        net = FakeNet(standard_pages())
        session = net.session()
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch.object(cs, "audit_pacing", return_value=["audit failure"]):
            code, report = cs.check(register(), Path(folder) / "report.json", session)
        self.assertEqual({result["outcome"] for result in report["results"]}, {"unchanged"})
        self.assertTrue(report["pacing_problems"])
        self.assertEqual(code, 1)


class Hashes(unittest.TestCase):
    def test_a_hash_and_size_are_recorded_for_every_response(self):
        net = FakeNet(standard_pages())
        _, report, on_disk = run_check(net)
        self.assertEqual(report, on_disk)
        by_url = {entry["url"]: entry for entry in report["requests"]}
        self.assertEqual(by_url[f"https://{COURT}/rules.pdf"]["sha256"], sha(RULES_PDF))
        self.assertEqual(by_url[f"https://{COURT}/rules.pdf"]["bytes"], len(RULES_PDF))
        self.assertEqual(report["hosts"][COURT]["robots_sha256"], sha(DELAY_AFTER_BLANK_LINES.encode()))
        self.assertEqual([result["outcome"] for result in report["results"]], ["unchanged", "unchanged"])
        self.assertEqual([result["id"] for result in report["results"]], ["S-01", "S-02"])

    def test_changed_bytes_are_reported_and_exit_one(self):
        pages = standard_pages()
        pages[f"https://{COURT}/rules.pdf"] = (200, RULES_PDF + b" amended")
        code, report, _ = run_check(FakeNet(pages))
        result = report["results"][0]
        self.assertEqual(result["outcome"], "changed")
        self.assertEqual(result["sha256"], sha(RULES_PDF + b" amended"))
        self.assertEqual(result["registered_sha256"], sha(RULES_PDF))
        self.assertEqual(code, 1)

    def test_bodies_are_saved_only_when_asked_and_match_their_hashes(self):
        with tempfile.TemporaryDirectory() as outside:
            _, report, _ = run_check(FakeNet(standard_pages()), save_dir=outside)
            for entry in report["requests"]:
                self.assertEqual(sha((Path(outside) / entry["saved_as"]).read_bytes()), entry["sha256"])
        _, report, _ = run_check(FakeNet(standard_pages()))
        self.assertTrue(all(entry["saved_as"] is None for entry in report["requests"]))


class VisibleText(unittest.TestCase):
    PAGE = f"https://{GPO}/content/example.htm"

    def test_only_what_a_reader_sees_is_hashed(self):
        plain = cs.visible_text_sha256(b"<p>Rules of the court</p>")
        for body in (b"<p class='x' data-token=\"abc123\">Rules   of the\tcourt</p>",
                     b"<!-- built 12:01 --><p>Rules of the court</p><script>var t='<p>other</p>';</script>",
                     b"<style>p{color:red}</style><P>Rules of&#32;the court</P><a href='/moved/here'></a>"):
            with self.subTest(body=body):
                self.assertEqual(cs.visible_text_sha256(body), plain)
        self.assertNotEqual(cs.visible_text_sha256(b"<p>Rules of the courts</p>"), plain)
        self.assertEqual(plain, sha(b"Rules of the court"))

    def test_a_changed_token_with_the_same_normalized_text_is_reported_for_review(self):
        pages = standard_pages()
        pages[self.PAGE] = (200, SECTION.replace(b"form-AAA", b"form-BBB"), HTML)
        code, report, _ = run_check(FakeNet(pages))
        result = report["results"][1]
        self.assertEqual(result["outcome"], "changed")
        self.assertNotEqual(result["sha256"], result["registered_sha256"])
        self.assertEqual(result["text_sha256"], result["registered_text_sha256"])
        self.assertEqual((report["summary"], code), ({"changed": 1, "unchanged": 1}, 1))

    def test_changed_document_target_and_modal_contents_require_review(self):
        for old, new in (
            (b'<a href="/first.pdf">Synthetic guide</a>', b'<a href="/second.pdf">Synthetic guide</a>'),
            (b'<button data-content="First">Synthetic rule</button>',
             b'<button data-content="Second">Synthetic rule</button>'),
        ):
            with self.subTest(old=old):
                data = register()
                data["sources"][1].update(sha256=sha(old), bytes=len(old), text_sha256=cs.visible_text_sha256(old))
                pages = standard_pages()
                pages[self.PAGE] = (200, new, HTML)
                code, report, _ = run_check(FakeNet(pages), data)
                result = report["results"][1]
                self.assertEqual(result["text_sha256"], result["registered_text_sha256"])
                self.assertEqual((result["outcome"], code), ("changed", 1))

    def test_changed_text_is_a_change(self):
        pages = standard_pages()
        pages[self.PAGE] = (200, SECTION.replace(b"Synthetic section", b"Amended section"), HTML)
        code, report, _ = run_check(FakeNet(pages))
        self.assertEqual((report["results"][1]["outcome"], code), ("changed", 1))

    def test_a_page_not_served_as_html_gets_no_text_hash(self):
        pages = standard_pages()
        pages[self.PAGE] = (200, SECTION.replace(b"form-AAA", b"form-BBB"), {"Content-Type": "application/octet-stream"})
        code, report, _ = run_check(FakeNet(pages))
        self.assertEqual((report["results"][1]["outcome"], report["results"][1]["text_sha256"], code), ("changed", None, 1))

    def test_a_pdf_has_no_text_hash_so_any_changed_byte_is_a_change(self):
        pages = standard_pages()
        pages[f"https://{COURT}/rules.pdf"] = (200, RULES_PDF + b" ", {"Content-Type": "application/pdf"})
        code, report, _ = run_check(FakeNet(pages))
        self.assertEqual((report["results"][0]["outcome"], code), ("changed", 1))


class Refusals(unittest.TestCase):
    def test_a_disallowed_address_is_never_requested(self):
        data = register()
        data["sources"][0]["url"] = f"https://{COURT}/assets/pdf/rules.pdf"
        net = FakeNet(standard_pages())
        code, report, _ = run_check(net, data)
        self.assertNotIn(f"https://{COURT}/assets/pdf/rules.pdf", net.urls())
        self.assertEqual((report["results"][0]["outcome"], report["results"][0]["reason"]), ("refused", "robots_disallow"))
        self.assertFalse(report["results"][0]["requested"])
        self.assertEqual(code, 1)

    def test_an_unreadable_robots_file_stops_every_request_to_the_host(self):
        for page, outcome in (((403, b"forbidden"), "refused"), ((503, b"busy"), "transient"), ((None, b""), "transient"),
                              ((200, b"User-agent: *\nCrawl-delay: soon\n"), "refused")):
            with self.subTest(page=page[0]):
                pages = standard_pages()
                pages[f"https://{COURT}/robots.txt"] = page
                net = FakeNet(pages)
                code, report, _ = run_check(net)
                self.assertNotIn(f"https://{COURT}/rules.pdf", net.urls())
                self.assertEqual(report["results"][0]["outcome"], outcome)
                self.assertEqual(code, 1 if outcome == "refused" else 3)

    def test_one_retry_after_a_transient_failure_and_none_after_a_refusal(self):
        pages = standard_pages()
        pages[f"https://{COURT}/rules.pdf"] = (503, b"busy")
        net = FakeNet(pages)
        code, report, _ = run_check(net)
        self.assertEqual(net.urls().count(f"https://{COURT}/rules.pdf"), 2)
        self.assertEqual((report["results"][0]["outcome"], code), ("transient", 3))
        pages[f"https://{COURT}/rules.pdf"] = (404, b"gone")
        net = FakeNet(pages)
        code, report, _ = run_check(net)
        self.assertEqual(net.urls().count(f"https://{COURT}/rules.pdf"), 1)
        self.assertEqual((report["results"][0]["outcome"], report["results"][0]["reason"], code), ("refused", "http_404", 1))

    def test_check_does_not_follow_a_redirect(self):
        pages = standard_pages()
        pages[f"https://{COURT}/rules.pdf"] = (301, b"", {"Location": f"https://{COURT}/new-rules.pdf"})
        net = FakeNet(pages)
        code, report, _ = run_check(net)
        self.assertNotIn(f"https://{COURT}/new-rules.pdf", net.urls())
        self.assertEqual((report["results"][0]["outcome"], code), ("redirected", 1))


class FetchCommand(unittest.TestCase):
    def fetch(self, net, urls):
        with tempfile.TemporaryDirectory() as folder:
            return cs.fetch(urls, Path(folder) / "report.json", net.session())

    def test_a_redirect_to_a_permitted_host_is_followed_with_its_own_robots_reading(self):
        pages = standard_pages()
        link = f"https://{GPO}/link/uscode/28/1"
        pages[link] = (302, b"", {"Location": f"https://{COURT}/rules.pdf"})
        net = FakeNet(pages)
        code, report = self.fetch(net, [link])
        result = report["results"][0]
        self.assertEqual((result["outcome"], result["final_url"], result["redirected_from"]),
                         ("fetched", f"https://{COURT}/rules.pdf", link))
        self.assertLess(net.urls().index(f"https://{COURT}/robots.txt"), net.urls().index(f"https://{COURT}/rules.pdf"))
        log = [entry for entry in report["requests"] if entry["host"] == COURT]
        self.assertGreaterEqual(log[1]["start_s"] - log[0]["end_s"], 10.0)
        self.assertEqual(code, 0)

    def test_known_gpo_error_target_is_kept_as_evidence_and_refused(self):
        pages = standard_pages()
        original = f"https://{GPO}/content/absent.pdf"
        transit = f"https://{GPO}/next"
        error = f"https://{GPO}/error?code=publication"
        near = f"https://{GPO}/error-guide"
        unrelated = f"https://{COURT}/error"
        refs = [f"https://{GPO}/guide", f"https://{GPO}/court"]
        pages[original] = (302, b"", {"Location": transit})
        pages[transit] = (302, b"", {"Location": error})
        body = b"<html><p>Synthetic service notice</p></html>"
        pages[error] = (200, body, HTML)
        for ref, url in zip(refs, (near, unrelated)):
            pages[ref] = (302, b"", {"Location": url})
            pages[url] = (200, SECTION, HTML)
        net = FakeNet(pages)
        code, report = self.fetch(net, [original, *refs])
        bad, *good = report["results"]
        self.assertEqual((code, bad["outcome"], bad["reason"]), (1, "refused", "redirect_to_error_page"))
        self.assertEqual((bad["status"], bad["bytes"], bad["sha256"]), (200, len(body), sha(body)))
        self.assertEqual((bad["redirected_from"], bad["final_url"], bad["hops"]), (original, error, 2))
        self.assertEqual([r["outcome"] for r in good], ["fetched", "fetched"])
        self.assertEqual(report["pacing_problems"], [])
        self.assertEqual(net.urls().count(error), 1)

    def test_a_redirect_off_the_permitted_hosts_or_to_http_is_not_followed(self):
        for location in ("https://www.example.org/a.pdf", f"http://{COURT}/rules.pdf"):
            with self.subTest(location=location):
                pages = standard_pages()
                link = f"https://{GPO}/link/x"
                pages[link] = (302, b"", {"Location": location})
                net = FakeNet(pages)
                code, report = self.fetch(net, [link])
                self.assertEqual(len([url for url in net.urls() if "robots" not in url]), 1)
                self.assertEqual((report["results"][0]["outcome"], code), ("redirected", 1))


class CommandLine(unittest.TestCase):
    def run_main(self, net, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), tempfile.TemporaryDirectory() as lock:
            code = cs.main(list(args), session_factory=lambda save_dir=None: net.session(save_dir), lock_dir=lock)
        return code, out.getvalue(), err.getvalue()

    def test_check_writes_a_report_and_will_not_replace_one(self):
        with tempfile.TemporaryDirectory() as folder:
            register_path, report_path = Path(folder) / "register.json", Path(folder) / "report.json"
            register_path.write_text(json.dumps(register()), encoding="utf-8")
            net = FakeNet(standard_pages())
            code, out, _ = self.run_main(net, "check", "--register", str(register_path), "--report", str(report_path))
            self.assertEqual(code, 0)
            self.assertIn("2 unchanged; pacing problems: 0. Legal currency was not checked.", out)
            self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["exit"], 0)
            code, _, err = self.run_main(net, "check", "--register", str(register_path), "--report", str(report_path))
            self.assertEqual(code, 2)
            self.assertIn("choose a new report path", err)

    def test_an_invalid_register_is_refused_before_any_request(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = register()
            broken["sources"][0]["legally_reviewed_at"] = "2026-11-14"
            register_path = Path(folder) / "register.json"
            register_path.write_text(json.dumps(broken), encoding="utf-8")
            net = FakeNet(standard_pages())
            code, _, _ = self.run_main(net, "check", "--register", str(register_path), "--report", str(Path(folder) / "r.json"))
            self.assertEqual((code, net.calls), (2, []))

    def test_bodies_may_not_be_saved_inside_the_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            net = FakeNet(standard_pages())
            for inside in (cs.ROOT, cs.ROOT / "docs" / "bodies"):
                code, _, err = self.run_main(net, "check", "--report", str(Path(folder) / "r.json"), "--save-bodies", str(inside))
                self.assertEqual(code, 2)
                self.assertIn("outside this repository", err)
            self.assertEqual(net.calls, [])

    def test_fetch_needs_a_list_and_a_folder_and_only_permitted_addresses(self):
        with tempfile.TemporaryDirectory() as folder:
            net = FakeNet(standard_pages())
            report = str(Path(folder) / "r.json")
            self.assertEqual(self.run_main(net, "fetch", "--report", report)[0], 2)
            urls = Path(folder) / "urls.txt"
            for text in ("https://www.example.org/a.pdf\n", "", f"https://{COURT}/a\nhttps://{COURT}/a\n"):
                urls.write_text(text, encoding="utf-8")
                code, _, _ = self.run_main(net, "fetch", "--urls", str(urls), "--save-bodies", str(Path(folder) / "b"), "--report", report)
                self.assertEqual(code, 2)
            self.assertEqual(net.calls, [])
            urls.write_text(f"# a survey list\nhttps://{COURT}/rules.pdf\n", encoding="utf-8")
            code, out, _ = self.run_main(net, "fetch", "--urls", str(urls), "--save-bodies", str(Path(folder) / "b"), "--report", report)
            self.assertEqual(code, 0)
            self.assertIn("1 fetched", out)


if __name__ == "__main__":
    unittest.main()
