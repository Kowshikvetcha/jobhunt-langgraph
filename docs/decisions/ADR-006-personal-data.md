# ADR-006: Public repo, private data

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
The repo is meant to be a public portfolio project, but it runs on one person's
résumé, contact details, salary expectations, work authorization, targeting
preferences and application history. The previous repo had personal facts
embedded in docs, docstrings, test fixtures and hard-coded values.

## Options considered
1. **Private repo** — no leak risk, but defeats the portfolio goal.
2. **Public repo with a strict data boundary** — code, neutral defaults and
   synthetic samples in git; everything personal in gitignored folders; an
   automated guard so a mistake can't be committed.

## Decision
Option 2:
- Gitignored: `data/` (profile, résumé, answers, `preferences.toml`,
  `models.toml`, `private_values.txt`), `state/` (all databases and artifacts), `.env`.
- Public `config/*.toml` holds neutral defaults; `data/*.toml` overrides them
  key by key (`deep_merge`).
- `samples/` holds a synthetic profile/JD for tests, demos and Studio.
- `scripts/pii_guard.py` runs as a pre-commit hook: it rejects staged files under
  `data/`/`state/`, `.env*` (except `.env.example`), any value listed in
  `data/private_values.txt` (numbers of 7+ digits, such as phones, salaries and
  dates, match whatever separators are used; phones match on their last 10
  digits, so a number listed with its country code is also caught without it), and
  e-mail addresses outside `example.com/.org/.net`. It never prints the value.
- Code ported from the old repo is scrubbed of personal facts as it is ported.

## Consequences
- The guard is only as good as `data/private_values.txt`: fill it in. The
  sections and rules are in `samples/private_values.example.txt`.
- `git commit --no-verify` bypasses hooks — don't.
- Tests run in a throwaway project home and never read `data/`.

## Links
- `scripts/pii_guard.py`, `src/jobhunt/core/pii.py`, `tests/test_pii.py`, `.pre-commit-config.yaml`
