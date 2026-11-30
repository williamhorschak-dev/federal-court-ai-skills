#!/usr/bin/env python3
"""Request federal sources politely and record content hashes; never certify law.

  python -I scripts/check_sources.py check --report OUT.json
  python -I scripts/check_sources.py fetch --urls LIST.txt --save-bodies DIR --report OUT.json

check requests every address in docs/federal-sources.json once and compares the SHA-256 and
size of each response with the register. A byte change requires review. HTML records also carry
a normalized text hash for comparing changed pages. fetch requests survey addresses and keeps
the response bodies in a folder outside this repository.
Neither command edits the register.

How it behaves on a host:

- The host's robots file is requested before anything else on that host, and is read by this
  script's own parser. A Crawl-delay line counts wherever it appears in a matching group, and
  also when it appears outside every group. Blank lines do not end a group.
- Requests to one host are spaced by the larger of 2.5 seconds and the host's Crawl-delay,
  measured from the end of one response to the start of the next request, beginning with the
  first request after the robots file.
- An address the robots file disallows is not requested. A robots file that cannot be read
  (any answer but 200, 404 or 410), or that states a delay this script cannot parse, stops
  every request to that host.
- One request per address, with one retry after a timeout, a connection failure, 429 or 5xx.
- Only https addresses on the permitted hosts. check does not follow redirects. fetch follows
  up to five, each one checked and paced like any other request.

After a run the script audits its own request log. A gap shorter than the host required is a
failure of the run, whatever the hashes say.

Exit status: 0 every source unchanged (check) or fetched (fetch); 1 a source changed, was
refused or redirected, or the pacing audit failed; 3 only transient failures; 2 invalid
input. A matching hash shows that the bytes are the same. It does not show that any law is
current, and a changed hash does not show what changed.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import html
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import time
import urllib.error
from urllib.parse import quote, urljoin, urlsplit
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import federal_sources as fs  # noqa: E402

REGISTER = ROOT / "docs/federal-sources.json"
USER_AGENT = "Mozilla/5.0 (compatible; federal-court-ai-skills-source-check/1.0)"
AGENT_TOKEN = "federal-court-ai-skills-source-check"
MIN_GAP = 2.5
MAX_DELAY = 120.0
TIMEOUT = 90
MAX_BYTES = 64 * 1024 * 1024
MAX_HOPS = 5
REDIRECTS = (301, 302, 303, 307, 308)
TOLERANCE = 1e-5
WAIT_MARGIN = 0.05


class RobotsError(ValueError):
    """The robots file states something this script will not guess at."""


class Robots:
    """The rules and the crawl delay that apply to this script on one host."""

    def __init__(self, rules=(), delay=None, policies=()):
        self.rules = tuple(rules)
        self.delay = delay
        self.policies = tuple(policies)

    def allows(self, target):
        """Longest matching rule wins; on a tie, Allow wins; no matching rule means allowed."""
        if any(not policy.allows(target) for policy in self.policies):
            return False
        target = _canonical(target)
        best = None
        for allow, pattern in self.rules:
            if _matches(pattern, target):
                key = (len(pattern), allow)
                if best is None or key > best:
                    best = key
        return True if best is None else best[1]


def _matches(pattern, target):
    # Literal chunks in order; anchor the last chunk separately. No regex backtracking.
    anchored = pattern.endswith("$")
    parts = (pattern[:-1] if anchored else pattern).split("*")
    if len(parts) == 1:
        return target == parts[0] if anchored else target.startswith(parts[0])
    if not target.startswith(parts[0]):
        return False
    pos, limit = len(parts[0]), len(target)
    if anchored:
        if not target.endswith(parts[-1]):
            return False
        limit -= len(parts[-1])
    for chunk in (parts[1:-1] if anchored else parts[1:]):
        if chunk:
            found = target.find(chunk, pos, limit)
            if found < 0:
                return False
            pos = found + len(chunk)
    return pos <= limit


def _canonical(value):
    # Decode unreserved octets only. Keep reserved boundaries and path case intact.
    def normalize(match):
        char = chr(int(match.group()[1:], 16))
        return char if char.isascii() and (char.isalnum() or char in "-._~") else match.group().upper()
    return re.sub(r"%[0-9a-fA-F]{2}", normalize, quote(value, safe="/?:@!$&'()*+,;=%-._~"))


def _delay(value):
    try:
        seconds = float(value)
    except ValueError:
        raise RobotsError(f"Crawl-delay is not a number: {value!r}") from None
    if not math.isfinite(seconds) or seconds < 0:
        raise RobotsError(f"Crawl-delay is not a usable number: {value!r}")
    if seconds > MAX_DELAY:
        raise RobotsError(f"Crawl-delay of {value} seconds is longer than this script will wait")
    return seconds


def parse_robots(text, token=AGENT_TOKEN):
    """Read a robots file for one agent token. Blank lines and comments never end a group."""
    token = token.lower()
    groups, current, naming, orphan_rules, orphan_delays = [], None, False, [], []
    orphan_extra = []
    for raw in text.removeprefix("\ufeff").splitlines():
        line = raw.split("#", 1)[0].strip()
        key, separator, value = line.partition(":")
        if not line or not separator:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if current is None or not naming:
                current = {"agents": [], "rules": [], "delays": [], "extra": []}
                groups.append(current)
            current["agents"].append(value.lower())
            naming = True
            continue
        naming = False
        if key == "crawl-delay":
            (current["delays"] if current is not None else orphan_delays).append(value)
        elif key in ("allow", "disallow") and value:
            (current["rules"] if current is not None else orphan_rules).append((key == "allow", value))
        elif key in ("request-rate", "visit-time"):
            (current["extra"] if current is not None else orphan_extra).append(key)
    policies, delays = [], []
    def include(rules, values, extra):
        if extra:
            raise RobotsError("unsupported applicable scheduling directive")
        if any(not rule.startswith("/") or re.search(r"%(?![a-fA-F0-9]{2})", rule)
               for _, rule in rules):
            raise RobotsError("unsupported robots path")
        delays.extend(_delay(value) for value in values)
        policies.append(Robots([(allow, _canonical(rule)) for allow, rule in rules]))
    include(orphan_rules, orphan_delays, orphan_extra)
    buckets = {}
    for group in groups:
        if any(agent == "*" or (agent and agent in token) for agent in group["agents"]):
            # Merge repeated groups of the same specificity, never import an Allow
            # from a different specificity into a matching group's rules.
            rank = max((len(a) for a in group["agents"] if a != "*" and a and a in token), default=0)
            rules, values, extra = buckets.setdefault(rank, ([], [], []))
            rules.extend(group["rules"])
            values.extend(group["delays"])
            extra.extend(group["extra"])
    for rules, values, extra in buckets.values():
        include(rules, values, extra)
    return Robots(delay=max(delays) if delays else None, policies=policies)


class Response:
    def __init__(self, status, headers=None, body=b"", error=None):
        self.status = status
        self.headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        self.body = body
        self.error = error


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def network_fetch(url):
    """One HTTP request, no redirect followed."""
    opener = urllib.request.build_opener(_NoRedirect)
    limit = 512 * 1024 if urlsplit(url).path == "/robots.txt" else MAX_BYTES
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with opener.open(request, timeout=TIMEOUT) as reply:
            return Response(reply.status, dict(reply.headers.items()), reply.read(limit + 1))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(limit + 1)
        except Exception as error:
            return Response(None, error=f"{type(error).__name__}: {error}")
        return Response(exc.code, dict(exc.headers.items()) if exc.headers else {}, body)
    except Exception as exc:  # timeout, DNS, TLS, reset
        return Response(None, error=f"{type(exc).__name__}: {exc}")


def visible_text_sha256(body):
    """SHA-256 of normalized HTML text: comments, scripts, styles and tags removed, character
    references decoded, white space collapsed. Attribute values, such as form tokens and link addresses,
    are not part of it."""
    text = body.decode("utf-8", "replace")
    text = re.sub(r"(?is)<!--.*?-->", " ", text)
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text)
    text = html.unescape(re.sub(r"(?s)<[^>]*>", " ", text))
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


def _transient(response):
    return response.status is None or response.status == 429 or response.status >= 500


def _stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def _target(url):
    parts = urlsplit(url)
    return (parts.path or "/") + ("?" + parts.query if parts.query else "")


class HostState:
    def __init__(self):
        self.state = "unread"  # unread, ok, none, refused, unavailable
        self.reason = None
        self.robots = Robots()
        self.gap = MIN_GAP
        self.ready_at = None
        self.last_end = None
        self.robots_status = None
        self.robots_sha256 = None


class Session:
    """Every request goes through request(), which is the only place that waits."""

    def __init__(self, fetch=network_fetch, clock=time.monotonic, sleep=time.sleep,
                 wall=lambda: datetime.now(timezone.utc), save_dir=None):
        self.fetch, self.clock, self.sleep, self.wall, self.save_dir = fetch, clock, sleep, wall, save_dir
        self.hosts, self.log = {}, []
        self.origin = clock()
        self.receipts = {}

    def host(self, name):
        return self.hosts.setdefault(name, HostState())

    def request(self, url, kind):
        name = urlsplit(url).hostname
        state = self.host(name)
        before = self.clock()
        if state.ready_at is not None:
            # A sleep can return a little early, so ask again, a few times at most. The audit at the end of
            # the run judges the gaps that were actually achieved.
            for _ in range(3):
                remaining = state.ready_at - self.clock()
                if remaining <= 0:
                    break
                self.sleep(remaining + WAIT_MARGIN)
        start, started = self.clock(), self.wall()
        if state.ready_at is not None and not start >= state.ready_at:
            return Response(0, error="pacing_deadline_not_reached"), self._unsent()
        waited = start - before
        response = self.fetch(url)
        end, ended = self.clock(), self.wall()
        previous_end = state.last_end
        state.last_end = end
        state.ready_at = end + state.gap
        wire_status = response.status
        body = response.body or b""
        declared = response.headers.get("content-length")
        if (declared is not None and response.status == 200 and
                (not re.fullmatch("[0-9]+", declared) or declared.lstrip("0") != str(len(body)).lstrip("0"))):
            response = Response(0, error="response_length_mismatch")
            body = b""
        if len(body) > MAX_BYTES or (kind.startswith("robots") and len(body) > 512 * 1024):
            response = Response(0, error="response_exceeds_limit")
            body = b""
        entry = {"n": len(self.log) + 1, "url": url, "host": name, "kind": kind,
                 "required_gap_s": state.gap if previous_end is not None else None,
                 "started_at_utc": _stamp(started), "ended_at_utc": _stamp(ended),
                 "start_s": round(start - self.origin, 6), "end_s": round(end - self.origin, 6),
                 "waited_s": round(waited, 6), "status": wire_status, "error": response.error,
                 "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest() if response.status not in (None, 0) else None,
                 "text_sha256": (visible_text_sha256(body)
                                 if body and "html" in response.headers.get("content-type", "").lower() else None),
                 "location": response.headers.get("location"), "saved_as": None}
        if self.save_dir is not None and response.status not in (None, 0):
            entry["saved_as"] = _save(self.save_dir, entry["n"], url, body)
        if self.save_dir is not None:
            with (Path(self.save_dir) / "requests.partial.jsonl").open("a", encoding="utf-8") as journal:
                journal.write(json.dumps(entry) + "\n")
        self.log.append(entry)
        return response, entry

    @staticmethod
    def _unsent():
        return dict(bytes=None, sha256=None, text_sha256=None, location=None, unsent=True)

    def get(self, url, kind):
        """One request and at most one retry after a transient failure."""
        if url in self.receipts:
            return self.receipts[url]
        response, entry = self.request(url, kind)
        if _transient(response):
            response, entry = self.request(url, kind + "_retry")
        self.receipts[url] = (Response(response.status, response.headers, error=response.error), entry)
        return response, entry

    def ensure_robots(self, name):
        state = self.host(name)
        if state.state != "unread":
            return state
        response, entry = self.get(f"https://{name}/robots.txt", "robots")
        state.robots_status = entry.get("status")
        if entry.get("unsent"):
            state.state, state.reason = "refused", response.error
            return state
        if response.status == 200:
            try:
                state.robots = parse_robots(response.body.decode("utf-8-sig", "strict"))
                state.robots_sha256 = entry["sha256"]
                state.state = "ok"
            except (UnicodeDecodeError, RobotsError) as exc:
                state.state, state.reason = "refused", f"robots_unreadable: {exc}"
        elif response.status in (404, 410):
            state.state = "none"
        elif response.status == 0:
            state.state, state.reason = "refused", response.error
        elif _transient(response):
            state.state, state.reason = "unavailable", "robots_unavailable"
        else:
            state.state, state.reason = "refused", f"robots_http_{response.status}"
        state.gap = max(MIN_GAP, state.robots.delay or 0.0)
        # The delay just read governs the very next request, counted from the end of the robots response.
        state.ready_at = state.last_end + state.gap
        return state

    def source(self, url, follow=False, hops=0, trail=()):
        """Request one source address if its host's robots file allows it. Returns a result record."""
        result = {"url": url, "requested": False, "outcome": None, "reason": None, "status": None,
                  "bytes": None, "sha256": None, "text_sha256": None, "final_url": url, "hops": hops}
        if url in trail:
            result.update(outcome="refused", reason="redirect_cycle")
            return result
        if not fs._official(url):
            result.update(outcome="refused", reason="not_a_permitted_https_address")
            return result
        name = urlsplit(url).hostname
        state = self.ensure_robots(name)
        if state.state in ("refused", "unavailable"):
            result.update(outcome="transient" if state.state == "unavailable" else "refused", reason=state.reason)
            return result
        if not state.robots.allows(_target(url)):
            result.update(outcome="refused", reason="robots_disallow")
            return result
        response, entry = self.get(url, "source")
        if response.status == 0:
            result.update(requested=not entry.get("unsent", False), status=entry.get("status"), outcome="refused", reason=response.error)
            return result
        result.update(requested=True, status=response.status, bytes=entry["bytes"], sha256=entry["sha256"],
                      text_sha256=entry["text_sha256"])
        if response.status == 200:
            # GPO uses a 200 HTML response at this terminal route for missing publications.
            terminal = urlsplit(url)
            if trail and terminal.hostname in ("www.govinfo.gov", "govinfo.gov") and terminal.path == "/error":
                result.update(outcome="refused", reason="redirect_to_error_page")
            else:
                result["outcome"] = "fetched"
        elif response.status in REDIRECTS:
            location = urljoin(url, entry["location"] or "")
            result.update(outcome="redirected", reason=location)
            if follow and hops < MAX_HOPS and fs._official(location):
                onward = self.source(location, follow=True, hops=hops + 1, trail=trail + (url,))
                onward["redirected_from"] = url
                return onward
        elif _transient(response):
            result.update(outcome="transient", reason=response.error or f"http_{response.status}")
        else:
            result.update(outcome="refused", reason=f"http_{response.status}")
        return result

    def run(self, urls, follow=False):
        """Robots files first, then the sources, always taking the host that is ready soonest."""
        queues = {}
        for url in urls:
            queues.setdefault(urlsplit(url).hostname if fs._official(url) else "", []).append(url)
        for name in queues:
            if name:
                self.ensure_robots(name)
        results = {}
        while any(queues.values()):
            name = min((n for n in queues if queues[n]),
                       key=lambda n: (self.hosts[n].ready_at or 0.0) if n in self.hosts else 0.0)
            url = queues[name].pop(0)
            results[url] = self.source(url, follow=follow)
        return [results[url] for url in urls]


def _save(folder, number, url, body):
    name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(urlsplit(url).path).name)[:80] or "index"
    target = Path(folder) / f"{number:03d}"
    target.mkdir(parents=True, exist_ok=False)
    (target / name).write_bytes(body)
    return f"{number:03d}/{name}"


def audit_pacing(log, hosts):
    """Check the request log itself: on each host, every request after the first starts no sooner than the
    host's gap after the previous response ended."""
    problems, last_end = [], {}
    for entry in log:
        name = entry["host"]
        if name in last_end:
            gap, required = entry["start_s"] - last_end[name], entry["required_gap_s"]
            if gap + TOLERANCE < required:
                problems.append(f"request {entry['n']} to {name} started {gap:.3f} s after the previous response; "
                                f"{required:g} s required")
        last_end[name] = entry["end_s"]
    return problems


def load_register(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=fs._unique_object, parse_constant=fs._invalid_constant)
    errors = fs.validate(data)
    if errors:
        raise ValueError("\n".join(errors))
    return data


def _outside_repository(folder):
    resolved = Path(folder).resolve()
    return resolved != ROOT.resolve() and ROOT.resolve() not in resolved.parents


def _finish(session, results, report_path, command, extra):
    problems = audit_pacing(session.log, session.hosts)
    outcomes = [result["outcome"] for result in results]
    bad = [o for o in outcomes if o in ("changed", "refused", "redirected")]
    code = 1 if (bad or problems) else 3 if "transient" in outcomes else 0
    report = {
        "python_version": sys.version.split()[0], "generated_at_utc": _stamp(session.wall()), "command": command, "user_agent": USER_AGENT,
        "minimum_gap_seconds": MIN_GAP,
        "gap_rule": "from the end of one response to the start of the next request on the same host",
        "hosts": {name: {"robots_state": state.state, "robots_status": state.robots_status,
                         "robots_sha256": state.robots_sha256, "crawl_delay_seconds": state.robots.delay,
                         "gap_seconds": state.gap, "reason": state.reason}
                  for name, state in sorted(session.hosts.items())},
        "requests": session.log, "results": results, "pacing_problems": problems,
        "summary": {outcome: outcomes.count(outcome) for outcome in sorted(set(outcomes))},
        "meaning": "A matching hash shows the same bytes, not current law. A changed hash does not show what changed.",
        "exit": code,
    }
    report.update(extra)
    with open(report_path, "x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    return code, report


def check(register, report_path, session):
    sources = register["sources"]
    fetched = session.run([source["url"] for source in sources])
    results = []
    for source, result in zip(sources, fetched):
        result = dict(result, id=source["id"], registered_sha256=source["sha256"], registered_bytes=source["bytes"],
                      registered_text_sha256=source["text_sha256"])
        if result["outcome"] == "fetched":
            same = result["sha256"] == source["sha256"] and result["bytes"] == source["bytes"]
            result["outcome"] = "unchanged" if same else "changed"
            result["same_normalized_text"] = (None if source["text_sha256"] is None
                                              else result["text_sha256"] == source["text_sha256"])
        results.append(result)
    return _finish(session, results, report_path, "check", {})


def fetch(urls, report_path, session):
    results = session.run(urls, follow=True)
    return _finish(session, results, report_path, "fetch", {})


@contextmanager
def single_run(folder):
    lock = Path(folder) / "federal-court-source-check.running"
    with lock.open("x", encoding="utf-8") as out:
        out.write("If the process stopped, confirm no checker is running before removal.\n")
    try:
        yield
    finally:
        lock.unlink()


def main(argv=None, session_factory=Session, lock_dir=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "fetch"))
    parser.add_argument("--report", required=True, help="path for the JSON report; an existing file is not replaced")
    parser.add_argument("--register", default=str(REGISTER), help="register to read (default: docs/federal-sources.json)")
    parser.add_argument("--urls", help="fetch: a text file with one https address per line")
    parser.add_argument("--save-bodies", help="folder outside this repository in which to keep each response body")
    args = parser.parse_args(argv)
    try:
        if Path(args.report).exists():
            raise ValueError(f"{args.report} exists; choose a new report path")
        if args.save_bodies is not None and not _outside_repository(args.save_bodies):
            raise ValueError("response bodies are kept outside this repository; choose another folder")
        if args.command == "fetch":
            if not args.urls or not args.save_bodies:
                raise ValueError("fetch needs --urls and --save-bodies")
            urls = [line.strip() for line in Path(args.urls).read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.startswith("#")]
            bad = [url for url in urls if not fs._official(url)]
            if bad or not urls or len(set(urls)) != len(urls):
                raise ValueError("every address must be a distinct https address on a permitted host: "
                                 + ", ".join(bad[:5]) if bad else "the address list is empty or repeats an address")
        else:
            register = load_register(args.register)
        if args.save_bodies is not None:
            folder = Path(args.save_bodies)
            folder.mkdir(parents=True, exist_ok=True)
            if any(folder.iterdir()):
                raise ValueError("choose an empty body folder for this run")
    except (OSError, ValueError) as exc:
        print(f"check_sources: {exc}", file=sys.stderr)
        return 2
    try:
        with single_run(lock_dir or tempfile.gettempdir()):
            session = session_factory(save_dir=args.save_bodies)
            if args.command == "fetch":
                code, report = fetch(urls, args.report, session)
            else:
                code, report = check(register, args.report, session)
    except OSError as exc:
        print(f"check_sources: {exc}", file=sys.stderr)
        return 2
    print(f"{len(report['requests'])} requests on {len(report['hosts'])} hosts; "
          + "; ".join(f"{count} {outcome}" for outcome, count in report["summary"].items())
          + f"; pacing problems: {len(report['pacing_problems'])}. Legal currency was not checked.")
    same_text = sum(1 for result in report["results"]
                    if result["outcome"] == "changed" and result.get("same_normalized_text"))
    if same_text:
        print(f"{same_text} of the changed responses have the same normalized text as the register. "
              "They still need review: a link target or text held in an attribute may have changed.")
    for problem in report["pacing_problems"]:
        print("pacing: " + problem, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
