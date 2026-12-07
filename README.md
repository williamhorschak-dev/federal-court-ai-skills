# Federal Court AI Skills

William Horschak maintains three draft AI skills for people representing themselves in
civil cases in federal district court. Use them to find the federal courts' national forms
page, find the forms page of the Eastern or Western District of Wisconsin, see where the
blank civil complaint starts in those two districts, or copy one factual paragraph
using the exact sentences you choose.

**Public preview. There is no stable release.** The three skills identify themselves as unreleased first drafts. A preview package, if offered, distributes those drafts. Two focus on Wisconsin. The national draft gives forms pointers. It also holds five adopted source statements, which its instructions give only in a copy the maintainer has designated. This repository designates no public copy, so those instructions call for forms pointers only in a copy you download. You can [read the five statements](skills/federal-civil-filings/references/national-forms.md) yourself.
No scored run of a model using these skills has been collected.
William Horschak publishes software
and general information as a nonlawyer. For Wisconsin circuit court writing, citation
checking and legal research, see his separate [Wisconsin Legal AI Skills](https://github.com/williamhorschak-dev/wisconsin-legal-ai-skills).

## Start here

You do not need to share anything about a case to use these two lookups.

**Where the blank complaint starts.** In the Eastern District of Wisconsin's packet the blank
non-prisoner civil complaint starts on PDF page 6. In the Western District's packet it starts on
PDF page 14. [Open the two packet maps](skills/federal-complaint-wi/references/complaint-outline.md).

**Looking for a national form?** [Browse 28 national form pages](docs/NATIONAL-FORMS.md)
by number or title. You can open the links without Python, an AI tool or case details.

For example, [AO 440. Summons in a Civil Action](https://www.uscourts.gov/forms-rules/forms/summons-a-civil-action)
is the link saved in S-100 on November 14, 2026 (UTC). The example shows a number lookup.
It makes no recommendation about which form fits a case.

To reproduce that lookup in a downloaded copy with Python 3.10 or later, run this command.
Use `python3` if that is the command on your system.

```sh
python skills/federal-civil-filings/scripts/federal_forms.py --form "AO 440"
```

**What is covered.**

| Coverage | What you get |
| --- | --- |
| National forms | The federal courts' national forms page and 28 named national form pages for use as references in any federal district court. Each has a source record. [Browse national form pages](docs/NATIONAL-FORMS.md). |
| Referral services or lawyer directories by location | [Find a starting point](skills/federal-complaint-wi/references/find-a-lawyer.md) in any of the 50 states, D.C. or five territories. In some places it is a referral service. Other entries link to a lawyer directory, a member list, or a list of local bars or referral programs. |
| Eastern and Western Districts of Wisconsin only | Each district's own forms page, what its clerk's office offers, the complaint packet maps, and writing help for one paragraph in your own words. |

You can read the maps and referral directory here on GitHub. To use a skill in your own AI tool, open **Code** above the file list, choose **Download ZIP**, and extract the archive. [Choose the skill folder to copy](docs/DOWNLOADS.md).

The packet maps describe two files saved on
November 14, 2026 (UTC). A court can replace its file.

## Start with your task

| What you want to do | Where to start |
| --- | --- |
| Find the federal courts' national forms page, or the page of a national form you name, for any federal district court | [Federal civil filings, the national draft](skills/federal-civil-filings/README.md). You can ask for the national index or a named national form page before filing, without naming a court. It points to a page and its source record. It chooses no form and says nothing about what a court accepts. |
| Find a Wisconsin district's forms page or see what its clerk's office offers | [Federal civil filings for Wisconsin](skills/federal-civil-filings-wi/README.md). Name the district. A forms pointer includes the court's link and the source record. |
| See the layout of a blank non-prisoner civil complaint | [Complaint packet maps](skills/federal-complaint-wi/references/complaint-outline.md). Jump to either district without sharing a case history. |
| Preview, correct, remove or copy one paragraph in your own words | [Federal complaint skill](skills/federal-complaint-wi/README.md). You choose the sentences and decide when to copy. |
| Find a lawyer referral service or a lawyer directory in the place you choose | [Lawyer referral services and directories](skills/federal-complaint-wi/references/find-a-lawyer.md). It covers all 50 states, D.C. and five territories. Each entry tells you whether to request a referral, look up a lawyer or find a local organization. |

## Try the examples

These examples show the expected answers. The writing example uses invented facts
and a hand-written reference reply. Real-host performance on the writing task is unmeasured.

### Find the first page of the blank complaint

> Where does the blank non-prisoner civil complaint start in the Western District of Wisconsin?

- Western District of Wisconsin starts the blank form on **PDF page 14**.
- Eastern District of Wisconsin starts the blank form on **PDF page 6**.

Count from the first page of each PDF.
The maps link directly to those pages in the court packets saved on November 14, 2026
(UTC). A court can replace its file. [See the two maps and court links](skills/federal-complaint-wi/references/complaint-outline.md).

### See exactly what you would copy

After the district maps have been offered, the person asks for an exact copy.

> Please include this as one paragraph: I paid for postage to mail my reply. I don't remember how much. Copy it just like that.

The expected copy block keeps the uncertainty and contains only the numbered paragraph.

```text
1. I paid for postage to mail my reply. I don't remember how much.
```

For a correction, the next example shows a person replacing what someone on the phone
said. Compare the [first preview](tests/fixtures/paragraph-step-controls/call-1-preview.md),
[corrected preview](tests/fixtures/paragraph-step-controls/call-2-corrected-preview.md)
and [final copy](tests/fixtures/paragraph-step-controls/call-3-copy.md).
For taking out one sentence and keeping the other, compare the
[two-sentence preview](tests/fixtures/paragraph-step-controls/trim-1-preview.md) with the
[preview after the second sentence is removed](tests/fixtures/paragraph-step-controls/trim-3-trimmed-preview.md).
You can also open the [plain-text postage example](tests/fixtures/complaint-copy-controls/copy-postage-dictated.txt).

### Try it from a clone

From the repository folder, run either command with Python 3.10 or later.

```sh
python skills/federal-civil-filings-wi/scripts/court_forms.py --court "Eastern District of Wisconsin"
python scripts/referral_reference.py show "Ohio"
```

The first command returns the Eastern District's *Forms for Pro Se Litigants* page
and source record S-29. The second prints only Ohio's public directory entry, with the
operator links, recorded fees and read dates. For example, Toledo's questionnaire is
the referral route. Its listed telephone number is for disability assistance with the
form. You can also [read the Ohio entry on GitHub](skills/federal-complaint-wi/references/find-a-lawyer.md#ohio).
Both commands run offline. The forms lookup also ships in the standalone Wisconsin civil filings skill.
From inside that skill's folder, run `python scripts/court_forms.py --court "Eastern District of Wisconsin"`.
The Ohio lookup requires the repository. In a standalone complaint skill, open
[`references/find-a-lawyer.md`](skills/federal-complaint-wi/references/find-a-lawyer.md#ohio)
to read the same entry without Python.

## Coverage and source dates

The Wisconsin civil filings skill asks which district you mean. It can report five adopted
statements about the Western District clerk's office and one about the Eastern District.
It states no filing rule, page limit or deadline. [Read the six statements and their sources](skills/federal-civil-filings-wi/references/clerks-office.md).
The court documents they report are the Western District's
[Notice to Self-Represented ("Pro Se") Parties](https://www.wiwd.uscourts.gov/sites/default/files/Pro_Se_Handout.pdf)
(source record S-51, a four-page PDF) and the Eastern District's
[Representing Yourself](https://www.wied.uscourts.gov/representing-yourself) page (source record S-16).
Both addresses were recorded on 2026-11-14 (UTC). A court can move or replace a page.
The national skill's copy of the statements gives the same two addresses.

For local information, the national civil filings draft asks which federal district court you mean.
For the national index or the page of a form you name, you can ask for the link without a court. It points to
the federal courts' national forms page and to 28 national form pages held in the source
register, and gives district detail only for the two Wisconsin districts, the only ones
whose own pages this project has read. It holds five adopted statements of what two
national pages say about their forms, and gives them only for a general question about
those pages and only in a copy identified locally as the merged edition. This repository
designates no public copy as that edition, so the instructions in a copy you download call
for forms pointers only.
[Read the five statements and their sources](skills/federal-civil-filings/references/national-forms.md).

The complaint skill offers both packet maps when you give no district. For prisoner,
habeas or Social Security matters, it points to the district's general forms listing.
Each referral entry gives its operator and source date, and nobody here called the numbers.

What the drafts do not do:

- Neither filings skill works out the court from a city, a case number or a cited rule.
- The Wisconsin filings skill stops when the court is not one of the two districts.
- Neither filings skill formats, drafts or reviews any document.
- The complaint skill does not arrange an account into a complaint or explain a legal idea.
- The packet maps describe two files saved from the courts' own websites on 2026-11-14 (UTC)
  and are not a check of either website made now.

Each of the three folders can be installed separately and contains the references its instructions use.

## Scope of the complaint skill

On 2026-11-15 the maintainer authorized work on a second skill for preliminary assessment.
On 2026-11-18 he narrowed that plan for the public federal complaint skill. Under that plan, the
skill is to show the named district's complaint form and guide (both districts if none is
named), help a person write selected facts in their own words, and teach causes of action,
standing and federal subject-matter jurisdiction separately using individually adopted
sources and invented examples.

The public federal complaint skill gives no personalized evaluation, directly or indirectly.
The person chooses the parties, claims, placement, relief and whether to file. Personalized
assessment stays private, on invented accounts. This product decision makes no claim of legal
clearance. Attorney review remains optional. This draft includes the two districts' complaint packet maps,
bar referral contacts and writing help for one factual paragraph in the person's own words.
None of the three general explanations has been adopted. See [AGENTS.md](AGENTS.md).

## What is here

- `skills/federal-civil-filings-wi/`: the frozen Wisconsin filings skill.
- `skills/federal-civil-filings/`: the unreleased national version of the first skill, for a person in any
  federal district court. It points to the federal courts' national forms page and to 28 national form
  pages held in the source register, and gives district detail only for the two Wisconsin districts, the
  only ones whose own pages this project has read. Its five adopted national statements are recorded in
  `docs/adopted-national-statements.json`.
- `skills/federal-complaint-wi/`: the first pieces of the complaint skill: an outline,
  writing help for one paragraph, and referral contacts.
- `docs/complaint-packages-inventory.json`: what the two districts' saved complaint packets
  print, page by page. The outline's pages, form quotations and line counts are tested
  against it.
- `docs/referral-contacts.json`: published contact details of lawyer referral services, with
  the pages they were read on, the numbers that are withheld and the numbers that are never
  offered. `scripts/referral_reference.py` refuses unless the skill's reference file is
  exactly what these contacts render to.
- `docs/federal-sources.json`: a register of official pages and files that were fetched and
  looked at. See [docs/SOURCE-MAINTENANCE.md](docs/SOURCE-MAINTENANCE.md).
- `docs/adopted-statements.json`: the clerk statements adopted for the frozen information skill,
  each with its source record, where in that source, and the passages that support it.
- `docs/adopted-national-statements.json`: the wording, evidence, conditions of use and adoption fields for N1 to N5. It is a separate file so that the frozen skill's record does not change.
- `docs/NATIONAL-FORMS.md` lists the 28 national form pages and the national index.
  After a catalog change, run `python scripts/national_forms_page.py write`, review the links
  and dates, then run `python scripts/national_forms_page.py check`.
- `scripts/`: the register validator, the source checker, the skill checker,
  the referral contact tool, the national forms page tool, an offline checker for five fixed complaint previews or copies,
  and an offline checker for hand-written replies in five one-paragraph writing sequences.
  The copy checker allows indented continuation lines. The reply checker requires a single logical
  line for the numbered paragraph. Its structural match still needs a person to read the whole reply.

## Download

[Get one skill and check a downloaded package](docs/DOWNLOADS.md).
For software attribution, see [CITATION.cff](CITATION.cff).

## What is not in this preview

The maintainer keeps a private workshop. It holds test material for which skill a host loads, statements
about law that are proposed and not adopted, and research on invented accounts. None of that is in this
repository. The three general legal lessons listed above are outside this preview.

Explore William Horschak's other projects on his [personal website](https://www.williamhorschak.com)
or follow his writing on [Substack](https://substack.com/@williamhorschak).

## Notice

William Horschak is not a licensed attorney. He publishes software and general information.
He does not review individual matters or give advice on them. The project makes no claim of
attorney review. Text that states or summarizes law enters
this repository only when the maintainer adopts it. Read [LEGAL_NOTICE.md](LEGAL_NOTICE.md).
