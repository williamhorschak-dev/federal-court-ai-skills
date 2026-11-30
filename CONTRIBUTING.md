# Contributing

This is a public preview maintained by one person. Read [AGENTS.md](AGENTS.md) first. Its rules
hold for every change.

- Report an ordinary software or documentation problem with the public issue form. For a security problem, follow [SECURITY.md](SECURITY.md). Use invented examples only.
  Do not post a real case, a filing, correspondence or contact details. The maintainer does not
  review individual matters.
- A sentence that states or summarizes law enters this repository only when the maintainer
  adopts it. A pull request that adds one is a proposal.
- Use no em dashes or en dashes. Add no AI-provider co-author or generated-by lines.

From a Git checkout with at least one commit, run these four commands before proposing a change. Use Python 3.10 or later and Git. On systems where Python is named python3, substitute that command below. Each must exit 0.

```sh
python scripts/federal_sources.py validate
python scripts/skill_tools.py validate
python scripts/referral_reference.py check
python -m unittest discover -s tests -v
```
