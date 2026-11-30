import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from test_check_sources import cs, FakeNet, register, standard_pages, COURT
from test_federal_sources import synthetic_register


class SourcePolicy(unittest.TestCase):
    def test_parser_handles_normal_policy_variants(self):
        rules = cs.parse_robots("\ufeffUsEr-AgEnT: *\r\nDiSaLlOw:\t/archive/\rCrAwL-DeLaY: 10.5")
        self.assertEqual(rules.delay, 10.5)
        self.assertFalse(rules.allows("/archive/index"))
        self.assertEqual(cs._canonical("/%61"), "/a")
        self.assertTrue(rules.allows("/Archive/index"))
        self.assertTrue(cs.parse_robots("User-agent: *\nAllow: /a\nDisallow: /a").allows("/a"))
        self.assertTrue(cs.parse_robots("User-agent: *\nDisallow:").allows("/a"))

    def test_only_applicable_scheduling_is_required(self):
        policy = "User-agent: another-agent\nCrawl-delay: unavailable\nUser-agent: *\nCrawl-delay: 10"
        self.assertEqual(cs.parse_robots(policy).delay, 10)
        for key in ("Request-rate", "Visit-time"):
            with self.assertRaises(cs.RobotsError):
                cs.parse_robots(f"User-agent: *\n{key}: unspecified")

    def test_different_specificities_stay_independently_binding(self):
        from unittest.mock import Mock
        permit, refuse = Mock(), Mock()
        permit.allows.return_value, refuse.allows.return_value = True, False
        combined = cs.Robots(policies=[permit, refuse])
        self.assertFalse(combined.allows("/index"))
        policy = "User-agent: *\nCrawl-delay: 3\nUser-agent: federal-court\nCrawl-delay: 5"
        self.assertEqual(cs.parse_robots(policy).delay, 5)

    def test_deadline_is_a_precondition(self):
        net = FakeNet(standard_pages())
        session = net.session()
        session.sleep = lambda seconds: None
        url = f"https://{COURT}/rules.pdf"
        result = session.source(url)
        self.assertNotIn(url, net.urls())
        self.assertEqual((result["outcome"], result["requested"]), ("refused", False))

    def test_retry_audit_uses_effective_policy(self):
        pages = standard_pages()
        url = f"https://{COURT}/robots.txt"
        pages[url] = [(503, b"busy"), pages[url]]
        session = FakeNet(pages).session()
        session.source(f"https://{COURT}/rules.pdf")
        self.assertEqual(cs.audit_pacing(session.log, session.hosts), [])
        self.assertEqual([e["required_gap_s"] for e in session.log], [None, cs.MIN_GAP, 10])

    def test_shared_destination_is_requested_once(self):
        pages = standard_pages()
        direct, alias = (f"https://{COURT}/{s}" for s in ("rules.pdf", "rules"))
        pages[alias] = (301, b"", {"Location": direct})
        net = FakeNet(pages)
        self.assertEqual([s["outcome"] for s in net.session().run([alias, direct], follow=True)],
                         ["fetched", "fetched"])
        self.assertEqual(net.urls().count(direct), 1)

    def test_empty_receipts_and_length_bound(self):
        from unittest.mock import patch
        with patch.object(cs, "MAX_BYTES", 2):
            url = f"https://{COURT}/small"
            for body, status in ((b"", 200), (b"abc", 0)):
                session = FakeNet({url: (200, body)}).session()
                response, receipt = session.request(url, "source")
                self.assertEqual(response.status, status)
                self.assertEqual(receipt["sha256"], hashlib.sha256(b"").hexdigest() if status else None)

    def test_pdf_requires_null(self):
        data = synthetic_register()
        pdf = next(s for s in data["sources"] if s["format"] == "pdf")
        for value in (False, "", 1, [], {}, "wrong", "a"*64):
            pdf["text_sha256"] = value
            self.assertTrue(cs.fs.validate(data), value)

    def test_journal_is_available_before_final_report(self):
        with tempfile.TemporaryDirectory() as folder:
            net = FakeNet(standard_pages())
            net.session(folder).source(f"https://{COURT}/rules.pdf")
            rows = [json.loads(line) for line in (Path(folder) / "requests.partial.jsonl").read_text().splitlines()]
            self.assertEqual([row["kind"] for row in rows], ["robots", "source"])
            for row in rows:
                self.assertEqual(hashlib.sha256((Path(folder)/row["saved_as"]).read_bytes()).hexdigest(), row["sha256"])

    def test_concurrent_local_run_is_refused(self):
        with tempfile.TemporaryDirectory() as folder, cs.single_run(folder):
            with self.assertRaises(FileExistsError), cs.single_run(folder):
                self.fail("second run entered")
    def test_report_identifies_its_interpreter(self):
        import sys
        from test_check_sources import run_check
        _, report, _ = run_check(FakeNet(standard_pages()))
        self.assertEqual(report["python_version"], sys.version.split()[0])

    def test_declared_length_checked_before_hashing(self):
        url = f"https://{COURT}/page"
        session = FakeNet({url: (200, b"ok", {"Content-Length":"3"})}).session()
        response, receipt = session.request(url, "source")
        self.assertEqual(response.error, "response_length_mismatch")
        self.assertEqual((receipt["status"], receipt["sha256"]), (200, None))


class Triage(unittest.TestCase):
    """Added in reconciliation: a changed page says whether its normalized text is the same; it is still a change."""

    def test_a_changed_page_reports_whether_its_normalized_text_is_the_same(self):
        from test_check_sources import GPO, HTML, SECTION, run_check
        page = f"https://{GPO}/content/example.htm"
        for body, same in ((SECTION.replace(b"form-AAA", b"form-BBB"), True),
                           (SECTION.replace(b"Synthetic section", b"Amended section"), False)):
            with self.subTest(same=same):
                pages = standard_pages()
                pages[page] = (200, body, HTML)
                code, report, _ = run_check(FakeNet(pages))
                self.assertEqual((report["results"][1]["outcome"], report["results"][1]["same_normalized_text"], code),
                                 ("changed", same, 1))
        _, report, _ = run_check(FakeNet(standard_pages()))
        self.assertEqual([result["same_normalized_text"] for result in report["results"]], [None, True])

    def test_the_command_says_that_same_text_still_needs_review(self):
        import contextlib
        import io
        from test_check_sources import GPO, HTML, SECTION
        pages = standard_pages()
        pages[f"https://{GPO}/content/example.htm"] = (200, SECTION.replace(b"form-AAA", b"form-BBB"), HTML)
        net = FakeNet(pages)
        with tempfile.TemporaryDirectory() as folder:
            register_path = Path(folder) / "register.json"
            register_path.write_text(json.dumps(register()), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = cs.main(["check", "--register", str(register_path), "--report", str(Path(folder) / "report.json")],
                               session_factory=lambda save_dir=None: net.session(save_dir), lock_dir=folder)
        self.assertEqual(code, 1)
        self.assertIn("1 of the changed responses have the same normalized text", out.getvalue())
        self.assertIn("They still need review", out.getvalue())

    def test_the_command_refuses_to_start_while_another_run_holds_the_lock(self):
        import contextlib
        import io
        net = FakeNet(standard_pages())
        with tempfile.TemporaryDirectory() as folder, cs.single_run(folder):
            register_path = Path(folder) / "register.json"
            register_path.write_text(json.dumps(register()), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = cs.main(["check", "--register", str(register_path), "--report", str(Path(folder) / "report.json")],
                               session_factory=lambda save_dir=None: net.session(save_dir), lock_dir=folder)
            self.assertEqual((code, net.calls), (2, []))

    def test_the_wait_margin_covers_a_few_milliseconds_of_clock_disagreement(self):
        self.assertGreaterEqual(cs.WAIT_MARGIN, 0.05)
        net = FakeNet(standard_pages())
        session = net.session()
        session.source(f"https://{COURT}/rules.pdf")
        log = [entry for entry in session.log if entry["host"] == COURT]
        self.assertGreaterEqual(log[1]["start_s"] - log[0]["end_s"], 10.0 + cs.WAIT_MARGIN - 1e-6)
