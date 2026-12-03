---
type: adr
tags: [jobhunt/adr, jobhunt/foundations, jobhunt/privacy]
source: docs/decisions/ADR-006-personal-data.md
milestone: M0
aliases: [ADR-006, "ADR 006", Public repo private data]
---

# ADR-006: Public repo, private data

> **Code, neutral defaults and synthetic samples in git; everything personal in gitignored `data/`, `state/` and `.env`; a pre-commit PII guard so a mistake cannot be committed.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- The repo is a public portfolio project, yet it runs on one person's résumé, contacts, salary expectations, work authorisation, preferences and application history.
- The previous repo had personal facts in docs, docstrings, fixtures and hard-coded values.

## Decision
- **Gitignored:** `data/` (profile, résumé, answers, `preferences.toml`, `models.toml`, `private_values.txt`), `state/` (all databases and artifacts), `.env`.
- **Public defaults:** `config/*.toml`; `data/*.toml` overrides them key by key (`deep_merge`).
- **Synthetic samples:** `samples/` holds a fictional profile and JD for tests, demos and Studio.
- **Guard:** `scripts/pii_guard.py` as a pre-commit hook rejects staged files under `data/`/`state/`, `.env*` (except `.env.example`), any value from `data/private_values.txt` (long numbers matched whatever the separators, phones on their last 10 digits) and e-mail addresses outside `example.com/.org/.net`. It never prints the value.
- Code ported from the old repo is scrubbed as it is ported.

## Alternatives considered
| Option | Verdict |
|---|---|
| Private repo | no leak risk, but defeats the portfolio goal |
| **Public repo, strict data boundary** (chosen) | code public, data private, automated guard |

## Consequences / trade-offs
- The guard is only as good as `data/private_values.txt` — fill it in (sections and rules in `samples/private_values.example.txt`).
- `git commit --no-verify` bypasses hooks: don't.
- Tests run in a throwaway project home and never read `data/`.

## Where in the code
- [[core-pii]] — loading private values, matching rules
- [[core-settings]] — `deep_merge` of config and data
- [[Pre-commit and PII guard]] — `scripts/pii_guard.py`, `.pre-commit-config.yaml`
- [[data-folder]] · [[data-private-values]] · [[samples-folder]] · [[env-file]]
- [[Test suite#test_pii.py]]

## Concepts
- [[Env isolation]] — the same "own, explicit config" stance
- [[Profile minimisation]] · [[Reversible masking]] — later layers built on `private_values.txt`

## Related ADRs
- [[ADR-007-tracing]] — the same values masked in traces
- [[ADR-016-profile-minimisation]] — what the LLM may see
- [[ADR-027-reversible-masking]] — masking text an LLM rewrites
- [[ADR-038-mail-privacy]] — mail kept local

## Related
- [[Decisions MOC]]
- [[Privacy model]]
- [[Ch02-tooling]]
- [[config-settings]]
- [[Repository layout]]
