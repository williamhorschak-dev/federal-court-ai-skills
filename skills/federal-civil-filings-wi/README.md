# federal-civil-filings-wi

An unreleased first draft of a skill for civil filings in the United States District Courts
for the Eastern and Western Districts of Wisconsin.

What this draft does:

- establishes which court a person's case is in, by asking, and stops when the court is
  not one of the two districts;
- points to that court's own page of forms for people representing themselves, with the
  project source record the pointer comes from;
- reports what that court's own material says about its clerk's office, in statements the
  maintainer adopted, each with its source.

What it does not do yet: state any filing rule, page limit or deadline, or format, draft or
review any document.

```
SKILL.md                    the instructions a host loads
references/which-court.md   how the court is established and what is covered for each answer
references/clerks-office.md what each court's own material says about its clerk's office
references/courts.json      the two courts and their forms pages, copied from the source register
scripts/court_forms.py      looks up a stated court's forms page; refuses anything else
LEGAL_NOTICE.md             the project's legal notice
LICENSE                     MIT
MANIFEST.sha256             a hash of every other file in this folder
```

The folder works on its own. It needs no other skill. The script needs Python 3.10 or
later and nothing else, and never fetches anything.

William Horschak is not a licensed attorney. Nothing here is legal advice, and nothing here
has been reviewed by an attorney.
