# federal-civil-filings

An unreleased first draft of a skill for civil filings in any United
States district court. The maintainer decided on 2026-11-22 that the filings skill is to
cover every federal district. The earlier folder, `federal-civil-filings-wi`, is frozen
and is left unchanged beside this one.

What this draft does:

- asks which court the person means for local or court-specific help, and stops when the court is a
  state court, a court of appeals or a bankruptcy court, or the case is criminal;
- points to the federal courts' national forms page, or to the national page of a form the
  person names, with the project source record each pointer comes from. If you have not filed, you can ask for the
  national index or a particular national form page by title or number. The skill can
  give that link without asking for a court. For local forms, name the court.
- reports five statements of what two national pages say about national and local forms.
  The maintainer's merge of PR 39 enables the five. The first accompanies the second and
  third only on general questions about the national page;
- for the Eastern and Western Districts of Wisconsin, the only districts whose own pages
  this project has read, points to that court's own forms page and reports what its
  material says about its clerk's office, in statements the maintainer adopted earlier.

What it does not do: state any filing rule, page limit or deadline; say which form fits a
person's situation or that any court accepts a form; give anything from the website of a
district this project has not read; confirm that a court name is a real district court; or
format, draft or review any document.

```
SKILL.md                       the instructions a host loads
references/which-court.md      how the court is established and what this draft has for each answer
references/national-forms.md   what the national pages say about their forms (five adopted statements)
references/national-forms.json the national forms page and 28 national form pages, copied from the source register
references/courts.json         the two districts whose pages were read, and their forms pages
references/clerks-office.md    what each of those two courts' own material says about its clerk's office
scripts/federal_forms.py       looks up the national page, a named form's page or a stated court's page; refuses anything else
LEGAL_NOTICE.md                the project's legal notice
LICENSE                        MIT
MANIFEST.sha256                a hash of every other file in this folder
```

The national and frozen Wisconsin descriptions overlap for Wisconsin requests. This project has no
host-routing result for the pair. For an intentional trial, select this folder explicitly.
When installing the maintainer-merged edition, identify that origin for the host in local
installation information. An unlabelled copy gives only requested national pointers.
The folder works on its own. It needs no other skill. The script needs Python 3.10 or
later and nothing else, and never fetches anything.

William Horschak is not a licensed attorney. Nothing here is legal advice, and nothing here
has been reviewed by an attorney.
