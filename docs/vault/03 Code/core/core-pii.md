---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/privacy]
source: src/jobhunt/core/pii.py
milestone: M0
aliases: [core/pii.py, jobhunt.core.pii, Masker, find_private]
---

# core/pii.py

> **Private values that must never leave the machine: load them, build patterns that match however they are written, find them, mask them, and reversibly mask text an LLM rewrites.**

## Purpose

One source of truth for personal data: [[data-private-values]] (gitignored), one literal per line. This module turns those values into patterns and offers three uses: **finding** them (the pre-commit guard, which never prints the value), **masking** them one way (LangSmith traces, LLM prompts), and **reversible masking** with numbered placeholders for text an LLM rewrites and the code then restores (tailoring).

## Where it sits

- **Used by:** `scripts/pii_guard.py` ([[Pre-commit and PII guard]]), [[core-tracing]] (trace anonymizer), [[tailor-resume]] and [[tailor-checks]] (`Masker`), [[tracker-nodes]] and [[tracker-prompts]] (mail masked before the LLM), [[triage-profile]], [[evals-suites]].
- **Calls:** nothing but the standard library.

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `MIN_LEN` | const | 4: shorter lines are ignored |
| `EMAIL_RE` / `ALLOWED_EMAIL_DOMAINS` | consts | any e-mail; only `example.com/.org/.net` are allowed in public files |
| `load_private_values(path)` | function | non-comment lines, de-duplicated, **longest first** |
| `NATIONAL_DIGITS` / `DIGIT_GAP` | consts | 10 digits; up to 3 separator characters between digits |
| `literal_patterns(values)` | function | number-like values match their digits with any separators; others match case-insensitively |
| `find_private(text, patterns)` | function | `(pattern_index, line_number)` per hit, never the value |
| `foreign_emails(text)` | function | line numbers with an e-mail outside the example domains |
| `mask(text, patterns, token)` | function | `<private>` for values, `<email>` for addresses |
| `PLACEHOLDER_RE` | const | `[private-n]` |
| `Masker(patterns)` | class | `mask` gives each distinct value a stable numbered placeholder; `unmask` restores them; `values` maps placeholder → original |

## How it works

For a number-like value (7+ digits, mostly digits), the pattern is its digit sequence with `DIGIT_GAP` between digits. That way a phone number, a salary written with different grouping, or a date with slashes all match the same entry. Longer numbers match on their last 10 digits, so a number listed with a country code also matches when written without it. Every other value is an escaped, case-insensitive literal. A tested invariant: every value's pattern matches the value itself.

`Masker` keeps one mapping per résumé. The same value always gets the same placeholder, so [[tailor-checks]] can tell when a rewritten line uses a placeholder its source line did not have.

## Design decisions

- [[ADR-006-personal-data]] — one gitignored list, a pre-commit guard, masked traces.
- [[ADR-027-reversible-masking]] — numbered placeholders for LLM rewrites.
- [[ADR-007-tracing]] — the anonymizer built from these patterns.

## Concepts used

[[Reversible masking]] · [[Privacy model]] · [[Profile minimisation]]

## Libraries

[[lib-python-stdlib]] (`re`, `pathlib`)

## Config and data

Reads [[data-private-values]] (path from `paths.private_values` in [[config-settings]]).

## Tests

[[Test suite#test_pii.py]] (pattern invariant, separators, longest first, Masker round trip, tracing anonymizer).

## Gotchas

- Values are sorted longest first, so a full name is masked before a part of it.
- `find_private` reports only an index and a line number. The guard must not print the secret it found.
- A value with letters between its digits gets the literal as a fallback alternative in the pattern.

## Related

- [[Privacy model]]
- [[Reversible masking]]
- [[core-tracing]]
- [[Pre-commit and PII guard]]
- [[tailor-checks]]
- [[data-private-values]]
- [[pkg-core]]
