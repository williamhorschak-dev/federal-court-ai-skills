# Maintaining this repository

This repository is a public preview and is not a release. It holds three draft skill folders. Two focus on the federal district courts in
Wisconsin: `federal-civil-filings-wi`, which is frozen, and
`federal-complaint-wi`, the first piece of the planned complaint skill. Each skill must install and work
with no other skill present.

On 2026-11-22 the maintainer decided that the filings skill is to cover every federal district. An unreleased
national version, `federal-civil-filings`, sits beside the frozen folder. It gives district detail only for
districts whose own pages this project has read and registered. The maintainer's merge of PR 39 adopts the five national forms
statements in `docs/adopted-national-statements.json`. A draft or review instruction does not adopt them.

The maintainer is a nonlawyer publishing tools only. Do not imply that he represents users,
reviews their matters, or approves generated legal conclusions. Consulting an attorney is
not a condition of building or publishing this project; that is the maintainer's decision
of 2026-11-15. Make no claim of attorney review.

Rules that hold for every change:

- **The publisher gives general information and software.** The maintainer never receives,
  reviews or decides anything about a person's case. The public federal complaint skill does not
  assess the legal significance of a person's own facts, directly or indirectly. Do not say what claim fits,
  what allegation would make it stronger, whether the person has standing against someone
  for a particular remedy, or why a court can hear their case. Do not convey the same answer
  by a score, ranking, conditional verdict, matched example, choice of authority or request
  to confirm a legal conclusion. Give no odds. The person chooses their claims, defendants,
  relief, court and whether to file.
- **Where complaint writing help applies.** The public federal complaint skill covers non-prisoner
  civil complaints in the Eastern and Western Districts of Wisconsin. Show the named
  district's form and guide first, or offer both labeled outlines if neither district is
  named. A structure request takes no personal facts or Python. Prisoner, habeas and Social
  Security complaints stay as pointers.
  Teach causes of action, standing and federal subject-matter jurisdiction separately, using
  adopted sources and invented examples independent of the person's account. The person chooses the
  events, parties, section and relief they want to describe. Help arrange their own factual
  words, preserve who said what and their uncertainty, and ask optional neutral questions
  only about an event they chose to include. Allow skipping, correction and removal. Keep
  notes and unanswered questions outside the copyable text. The person controls legal
  sections and may leave them blank in a working draft.
- **Private research.** Keep personalized assessment work private and use invented accounts
  only. Keep that material outside publicly distributed files, including any repository
  made public.
- **What stays out.** Choosing a claim, a defense, a court, a form or a motion for a
  person. Saying whether or when to file, or that a paper is ready to file. Predicting
  what a judge will do. Reading an order to tell a person what it requires of them.
  Supplying a fact the person did not supply. Any contact with the publisher about a
  person's case. In the public federal complaint skill, do not apply a legal test to a
  person's story, suggest allegations for legal effect or invite confirmation of a legal
  conclusion. The person's factual draft includes only what they supply.
- **The frozen skill does not change.** `skills/federal-civil-filings-wi` stays general
  information, byte for byte, while routing dataset version 2 is frozen on it.
- **No legal text without adoption.** A sentence that states or summarizes law enters the
  repository only in a pull request the maintainer adopts. Mark proposals "proposal only;
  maintainer adoption required; not attorney-reviewed".
- **A check must enforce.** A tool refuses with a non-zero exit or it does not ship. A tool
  that cannot be exact does not ship.
- **No deadline calculation.** State a rule's text and its source; never compute a date.
- **Forms first.** Point to a court form before drafting anything a form covers.
- **Official sources only.** uscourts.gov and its subdomains, uscode.house.gov,
  govinfo.gov and supremecourt.gov. The last was added by the maintainer on 2026-11-15, after the
  requested GovInfo address for a decision in volume 594 returned an error page. Read each host's robots file first and obey it, including its crawl delay,
  parsed by this repository's own code. One request per address, one retry. Read scanned
  pages by eye before recording that they print no date. Render every page of a PDF and look
  at it before recording what its face shows: a watermark or stamp drawn as graphics is not in
  the text layer.
- **Nothing from a paid legal database or a bar association copy** goes in any file. The next
  rule permits recording published referral details from its named public sources only.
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
- **Every stated fact carries its source.** A rule number, limit, form number or date is
  tied to a record in `docs/federal-sources.json`, with the date printed on the source.
- **Synthetic facts only** in tests, templates and examples.
- **No em dashes or en dashes.**
- **No source archives, private matter records, credentials or paid content.** Saved
  response bodies stay outside the repository.

Run `python scripts/federal_sources.py validate`, `python scripts/skill_tools.py validate` and
`python -m unittest discover -s tests -v` before proposing a change. `python scripts/referral_reference.py check` must also exit 0; after a
change to `docs/referral-contacts.json`, run its `write` command and review the reference. After reviewing a change to a
skill folder, refresh its manifest with `python scripts/skill_tools.py manifest`. Use
`scripts/check_sources.py` for federal source requests. The separate referral research reads
public contact pages under decision 32. Do not write a one-off federal source fetcher. Report test totals as
collected, passed and skipped. Say what a check does not establish.

Keep Git authorship with the human contributors. Do not add AI-provider co-author trailers
or generated-by signatures to commits or pull requests. The shared `.claude/settings.json`
disables Claude Code's automatic attribution.
