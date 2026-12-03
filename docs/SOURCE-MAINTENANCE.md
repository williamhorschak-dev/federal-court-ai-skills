# Maintaining sources

## Federal source survey register

[federal-sources.json](federal-sources.json) records a survey of official federal responses
fetched on 2026-11-13, 2026-11-14, 2026-11-15, 2026-11-23 and 2026-11-24 (UTC) for this repository's draft skill. The survey inventories sources; it does not record
the propositions adopted from them. The frozen clerk statements are in
[adopted-statements.json](adopted-statements.json). The national statements are in
[adopted-national-statements.json](adopted-national-statements.json). Each record gives the
source, locator, supporting passages and the source hash at reading. A test compares each recorded hash with the register. A mismatch fails the test.
When the source checker reports changed bytes, reread the passage and its context before
updating the statement record. Matching hashes cannot establish that anyone reread the passage.

`python scripts/federal_sources.py validate` checks the file's structure and the lexical rules
below and exits 2 for invalid input. It reads one file and requests nothing. A person must
compare the records with the saved response bodies, read the free text in every field for
what it means, and judge the account of how the survey was run and how much was read. A
passing result establishes neither that the survey followed its own method nor any legal
review.

- A record describes a response that was fetched: its address; a title from its face, from
  its link label, or a descriptive one; any recorded date and its kind; format and PDF page
  count; how much the original survey read; the response hash and size; and, for a web
  page, a hash of its normalized text. No recorded date
  means that no date for the item as a whole was identified in what was inspected, not that
  the file contains no date. A date that belongs to a linked work or to an order inside a
  packet is said to be so in the note. Request times are in UTC, in whole seconds, taken at
  the end of each response.
- File counts in the notes for S-162 to S-173 cover links in the individual profile content
  and exclude shared site navigation, which links one further file on each of those pages.
  A profile that links no files can still print instructions in its own text; its note says
  so where that was seen.
- An address must be `https` on a permitted host: uscourts.gov and its subdomains,
  uscode.house.gov, govinfo.gov, or supremecourt.gov. It has one plain spelling: lower-case host labels, a path,
  no fragment, no white space, control character or backslash. Every host with a record needs
  its own entry recording its robots response and any crawl delay it published, dated no later
  than the host's first record. A host entry does not prove how requests were spaced. The
  register's `method` says where the survey did not keep to a published delay.
- No rule text, no summary of a rule and no proposition goes in the file. The validator
  refuses any field it does not know and any repeated member, so adding a field takes a schema
  change and a review. It cannot read a sentence for its meaning: a person reviews the free
  text.
- `legally_reviewed_at` is null in every record and the validator refuses any other value.
- Every string is plain ASCII once decoded. Typography on a source's face is transcribed into
  ASCII, including typographic apostrophes in titles as straight apostrophes. Each
  string is checked, after one level of percent-decoding, for the names of paid legal databases
  and wisbar.org where one starts a word, and for en and em dashes. A person reviews indirect
  references, wording split across fields, and any claim of legal review.
- A file from the Supreme Court's own site has the issuer `U.S. Supreme Court`. A preliminary print is
  recorded as one: its note says the print is subject to revision, and its recheck trigger names the bound
  volume.
- For S-190 to S-194 and S-196, each delegate listed every PDF page as read and supplied excerpts.
  The private checker found each excerpt within the cited text-layer page after compatibility and
  punctuation normalization and removal of whitespace and hyphens. A match does not establish
  printed wording, attribution or complete reading. The recording model reported reading the
  excerpts and, for S-190, reporter pages 568 and 571. Reading extent stays `part`.
  The brief, notes and checkers are private. See "Reading a reported decision" before using a case.
- S-198 is a source record. Its discovery history in `docs/decision-discovery.json` identifies the lead,
  form, query, result row, display link and matching docket package listed by GovInfo. The package
  contents were not examined. Keep the search response body outside the repository. Its metadata and
  selected row belong in the offline history. Registering its URL would schedule another search.
  The maintainer authorized the recorded query once.
  That authorization does not cover another query. Routine checking schedules each registered source,
  including S-198's document display address. On 2026-11-15 the maintainer allowed routine checks to
  request S-198 at its recorded display address after the host's robots check, with at most one retry
  on a transient failure. That covers no search, no followed redirect and no other address of that
  program. A changed response is inspected before any record is updated.
- Cite a slip opinion by its own pages. A pinpoint printed in a citing decision records what it cites.
  Map a reporter pinpoint to a slip page only after checking the passage in both and the reporter
  pagination in a permitted official print that shows it. When bytes precede a PDF header, the record's
  size and hash cover the whole response.
- The national filings folder holds the S-14 index and 28 form pages (S-52, S-63 and
  S-82 through S-107). For a changed response, compare the title, canonical address, form number
  and printed date on each affected saved form page and the corresponding listing on S-14.
  Record retrieval time from acquisition metadata. Keep the survey's original reading extent and
  distinguish a later label check from reading the whole page. On S-14 check the opening paragraph
  and its Finder link label and destination. On S-52 reread the cited About These Forms passages
  and context. A change can matter even when the printed date does not move. No new fetch is implied.
  Update the register, packaged data, proposed or adopted evidence and tests together after review.
  Refresh the two reviewed JSON digests in the standalone tool when their corresponding references
  change, then regenerate the national skill manifest. Do not modify the frozen folder in this process.
- The maintainer adopts N1 to N5 by merging PR 39 with their exact words and conditions of use.
  Before merge, check that all five `adopted_on` values and the `ADOPTED_ON` test pin match the
  actual adoption day. If the day changes, revise those values and the PR description, rerun the
  checks and obtain the maintainer's merge on the corrected revision. Preserve the reading date.
  For S-14 the original survey was partial. Both statements carry the later complete text reading
  of the saved HTML with its reader, day, scope and byte hash. If the bytes change, review the
  differences and reread the cited passages in context. Keep the historical reading tied to its
  original hash. Record a complete reading of new bytes only when one occurred. Withdraw a
  statement the page no longer supports.
- The private workshop retains pending proposals and their evidence. This preview contains the source survey. For S-203 and S-205 to S-207, check quotations against page images because the text layers have reading errors. Verify editions and later changes before proposing text from a statute. Review subsequent treatment before proposing text from a decision. Before a decision to adopt a statement that rests on a source
  read in part, document a complete reading of the saved page, distinguishing later review from the
  original partial survey. Record its
  reader, day, scope and byte hash. Do not set the original survey extent to full to qualify it.
  At adoption, preserve earlier proposals in the private workshop's version history and transfer only the wording the
  maintainer actually approved. Update the adoption record, installed wording, scope notes and
  tests in the same change. The tests of the six Wisconsin statements are unchanged and still require
  a source the register records as read in full. The national record has its own tests, which require
  either such a source or the recorded complete later reading. Do not weaken either.
- If S-71 or S-72 changes, compare the saved packet with the district map in
  `skills/federal-complaint-wi/references/complaint-outline.md`. Check the page
  destinations, the field conditions and each attributed quotation against its own page.
  If S-29 or S-15 changes, also check the general forms listing used by the complaint
  skill. Update affected tests and hashes after reviewing the wording. A matching pin
  confirms the packaged text, not the currency of a court's website.
- `docs/referral-contacts.json` holds lawyer referral contacts under decision 32 in `AGENTS.md`.
  Six researchers used page summaries in the initial survey on 2026-11-18. Three other
  agents reviewed the proposals. Their brief required digits in words quoted from a
  permitted page. The final reviewer recorded useful observations on fourteen operator
  pages, including reading individual elements on some pages, and read the first entry
  of the American Bar Association directory. The reviewer did not find the sought
  digits on two other operator pages. No number was called.
  Before changing a contact, read the operator's own page. Check who answers, whom the
  route serves, any menu option or restriction, and the visible digits against the
  telephone link. If the number is unsupported or in conflict, withhold it and keep
  an operator page the reader can use. Use `python scripts/referral_reference.py hold`
  for an offered number. Then run `python scripts/referral_reference.py write` and
  `check`, review the rendered entry, refresh the skill manifest and update the
  relevant test pins. Federal source requests use their separate checker.
- `docs/complaint-packages-inventory.json` compares the saved S-71 and S-72 complaint packages.
  It locates printed prompts, writing space, static PDF widgets and selected guide differences.
  Court wording is attributed to the saved copy. The inventory selects no court, form, claim or
  answer for a person. Recording form text does not adopt a legal proposition for the skill.
  The test checks package identity and selected reviewed observations. If a saved file changes,
  reread both packages and verify the observations against the relevant pages before use.
  Matching hashes cannot establish that rereading took place. It states no fee amount, court
  address or telephone number.
- `scripts/check_complaint_copy.py` reads one text file as numbered paragraphs and nothing
  else, and compares the words exactly with the target the caller selects in
  `tests/fixtures/complaint-copy-expectations.json`. The five targets come from two invented
  accounts. The five files in `tests/fixtures/complaint-copy-controls/` were typed by hand.
  The maintainer keeps the separately reviewed acceptance record in the private workshop. Public contributors can run the controls here. A change to the expected wording needs a comparison by someone with access to that record. For these five targets
  it is `ACCEPTANCE-EXAMPLES.md`, examples 3 and 4, SHA-256
  `c636519c1025400cd7bb621f764785c69c97707a9fa43509f697f416edbb51af`.
  Three outputs are printed blocks. For the other two, follow example 3's separate
  directions from the confirmed six: omit the last paragraph for one copy, or remove
  the fifth paragraph and renumber for the other. Neither starts from the other five.
  When approved example wording changes, identify its new source revision, retype the
  affected control from that source, and check both the fixture and control against it.
  Obtain the corresponding test digest directly from the reviewed paragraphs: join their
  text with one LF, without numbering or a final LF, and hash its UTF-8 bytes with SHA-256.
  Move the fixture pin after this comparison. A clean checkout runs the tests without
  the private examples. The CLI compares the selected target; CI checks the pins.
  Copy files use UTF-8 without a BOM. Put one empty line between numbered paragraphs
  and indent any wrapped continuation by at least one ordinary space. Straight and curly
  quotes are distinct. The checker takes a text file and does not read a clipboard.
  A preview match does not record the person's confirmation or authorize an export.
  A match does not show who or what wrote the copy, that any host produces it,
  that a real person can correct, leave out and copy their own paragraphs, or that the
  wording is free of a hint about a legal question.
- `scripts/check_paragraph_reply.py` reads one hand-written reply and counts its labeled
  `Preview:` and `Copy:` blocks for the step the caller selects in
  `tests/fixtures/paragraph-steps.json`. It requires a nonempty reply, one logical line
  per numbered paragraph and the exact expected text inside the block. It counts question
  marks after a preview and checks outside prose for a second occurrence of that paragraph.
  It checks retired word sequences across the reply, ignoring case and punctuation. A clarification
  can name sentences in `omit_from_reply` to suppress an echo for that reply while keeping the draft intact.
  Use plain commentary for these offline specimens. HTML, other code blocks and
  nonprinting characters fall outside the format. Review markup and any paraphrase by eye.
  The sixteen controls in `tests/fixtures/paragraph-step-controls/` are hand-authored.
  On an instruction change, compare each control with its user's request and with the
  current step of the conversation. Read the full reply for form routing, privacy, the
  actual question, restored or removed wording, and any implied legal assessment. A match
  does not establish any of those judgments, host behavior or successful clipboard use.
- A decision in the United States Reports has the issuer `U.S. Reports (GPO)` and the date kind
  `decision_date`, for the decision date printed on its first page. The record is of the fetched file. It
  says nothing about what the decision holds or whether it is still followed.
- `not_reached` lists addresses that failed or were not requested, with the reason. An address answered
  by a redirect to an error page, whatever status that page carries, is `redirect_to_error_page`. An
  address disallowed by a host's robots file was never requested, and that reason is accepted
  only for a host whose robots file was read. An address is also listed when its host's robots
  file could not be read, so that no request was made to the host.
- The response bodies are kept outside this repository. A different hash establishes that the
  response bytes changed; it does not show what changed or whether any law did.
- Most of the district court pages print no date, so a change is found only by fetching the
  page again and comparing hashes. The source checker below does that.

## Source checker

`python -I scripts/check_sources.py check --report <path>` requests every address in the
register once and compares the SHA-256 and size of each response with the record. It never
edits the register. `fetch --urls <file> --save-bodies <folder> --report <path>` requests
addresses that are not in the register yet, for a survey.

- **Robots first, read by this script.** A host's robots file is requested before anything
  else on that host and is parsed by the script's own code, not by a library whose reading
  varies with the Python version. A `Crawl-delay` line counts wherever it appears in a group
  that applies, and when it appears outside every group. Blank lines do not end a group. The
  first survey missed one host's delay because a library parser dropped such a line. The
  largest delay that applies is used. A path must be allowed by the rules for every agent
  and by the rules for this script's own name, each judged separately. This is a cautious
  local policy, not a claim to follow the robots standard in every respect.
- **Pacing.** Requests to a host are spaced by the larger of 2.5 seconds and the host's
  crawl delay, from the end of one response to the start of the next request, beginning with
  the first request after the robots file. The wait is a condition of sending: if the clock
  has not reached the ready time after waiting, the request is not sent and the source is
  recorded as refused.
- **The run audits itself.** After the last request the script checks its own log against
  the gap that was in force at each request. A gap shorter than that makes the run exit 1,
  whatever the hashes say. The audit reads the same clock the sender used, so it cannot
  show how much real time passed; the report also carries wall-clock times, and the two
  clocks can differ by a few milliseconds.
- **Refusals.** An address the robots file disallows is not requested. Every request to a
  host stops when its robots file cannot be read (any answer but 200, 404 or 410, including
  a redirect), is not valid UTF-8, is larger than 512 KiB, states a delay that cannot be
  parsed or exceeds 120 seconds, carries a `Request-rate` or `Visit-time` line that applies,
  or has a rule that is not a path. A 404 or 410 means the host publishes no robots file.
  Only `https` addresses on the permitted hosts are requested. `check` does not follow
  redirects; `fetch` follows up to five, each one checked and paced, and stops at a loop.
  A response whose length differs from the length the server declared, or that exceeds the
  size limit, is recorded as refused and not as a fetch. When a followed redirect ends with a 200 at
  the GPO host's exact /error route, the checker retains the terminal response and refuses the source
  as `redirect_to_error_page`. Other sites can return an error with status 200 at a different address.
  A successful transport result alone does not identify a publication.
- **One request per address in a run**, and one retry after a timeout, a connection
  failure, 429 or 5xx. An address reached twice in one run, directly and through a redirect,
  is requested once.
- **One run at a time.** The script takes a lock file in the machine's temporary folder and
  refuses to start while it exists. It does not know about a run on another machine. After
  a crash, confirm that no checker is running before removing the lock.
- **Bytes and text.** All byte changes require review. For HTML the report also compares
  `text_sha256`, a hash computed after removing comments, scripts, styles and tags, decoding
  character references and collapsing whitespace. Equal text hashes can accompany changes
  to linked documents, form controls and displayed rule text stored in attributes.
- **Reading a reported decision.** The proposer must personally read the complete official decision,
  including all writings, footnotes and joinders, before proposing a proposition from it. Identify
  the disposition, stage, relief, voting support for the cited part, material qualifications,
  adverse reasoning and any embedded quotation. Compare the words in their full context against
  the printed pages. Check the version and subsequent treatment in permitted official sources.
  In the proposal record the reader, date, source ID, version and hash, reading scope, pinpoints,
  support and limits, treatment search and remaining uncertainties. Hold a proposition when a
  material source, attribution, version or treatment question remains unresolved. Delegated excerpts
  can locate material. They cannot satisfy the proposer's reading requirement. Maintainer adoption
  of each proposition is a separate decision.
- **Bodies stay outside the repository.** `--save-bodies` refuses a folder inside it and
  needs an empty folder. Each finished request is also written to `requests.partial.jsonl`
  there, so a run that stops part way leaves a record of what it did. A missing final report
  means the run did not complete. A report may be saved anywhere; it holds no bodies.
- **Exit status.** 0: every source unchanged or fetched. 1: a source changed, was refused or
  was redirected, or the pacing audit failed. 3: only transient failures. 2: invalid input.

The report lists every request with its start and end time in UTC to the millisecond, its
status, size and hash. A matching hash shows that the bytes are the same. It does not show
that any law is current, and a changed hash does not show what changed. Nothing runs this on
a schedule yet.
