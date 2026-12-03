---
type: script
tags: [jobhunt/script, jobhunt/privacy, jobhunt/tooling]
source: .pre-commit-config.yaml, scripts/pii_guard.py, src/jobhunt/core/pii.py
milestone: M0
aliases: [pii_guard.py, pii-guard, pre-commit hooks, .pre-commit-config.yaml]
---

# Pre-commit and PII guard

> **Three local git hooks run on every commit: `pii-guard` (refuses personal data in this public repo), `ruff check --fix` and `ruff format`. All run with the project's own environment through `uv run`.**

## The hooks (.pre-commit-config.yaml)

| id | Entry | Files | Purpose |
|---|---|---|---|
| `pii-guard` | `uv run python scripts/pii_guard.py` | every staged file (`pass_filenames: true`) | block personal data ([[ADR-006-personal-data]]) |
| `ruff-check` | `uv run ruff check --fix` | `types: [python]` | lint, autofix ([[lib-ruff]]) |
| `ruff-format` | `uv run ruff format` | `types: [python]` | formatting |

- All are `repo: local` with `language: system`: pre-commit does not build its own virtualenvs; the hooks use the project's `.venv` via `uv run` ([[ADR-004-own-environment]], [[lib-uv]], [[lib-pre-commit]]).
- Install once: `uv run pre-commit install` (in the README's setup steps; see [[Runbook - first-time setup]]).
- Ruff settings live in `pyproject.toml` (`line-length = 100`, target `py312`, rule sets `E F I B UP SIM ASYNC`, `*.md` excluded, `ASYNC` ignored in `scripts/spikes/*`) — see [[config-pyproject]].

## What pii_guard.py blocks

For each staged file path:

1. **Personal-data locations**: anything under `data/` or `state/`, or any `.env*` file except `.env.example` → "personal-data location must never be committed".
2. **Private values**: any line matching a value from `data/private_values.txt` ([[data-private-values]]) → `file:line: contains a private value (Ja***)`. Only the first two characters plus `***` are printed, never the value.
3. **Real-looking e-mail addresses**: any address whose domain does not end in `example.com`, `example.org` or `example.net`.

Binary files (`.png .jpg .jpeg .gif .pdf .ico .db .sqlite`) and files that are not UTF-8 are skipped. Exit code 1 blocks the commit. If the values file is missing, it says so and only the path and e-mail checks run.

## How matching works (core/pii.py)

| Function | Does |
|---|---|
| `load_private_values(path)` | one literal per line; `#` comments and values shorter than 4 characters ignored; deduplicated, longest first (so a full name is masked before a first name) |
| `literal_patterns(values)` | number-like values (7+ digits: phones, salaries, dates) become a digit sequence allowing up to 3 separator characters between digits (`[^\w\n]{0,3}`), so `1200000` also catches `12,00,000`; numbers longer than 10 digits match on their last 10 (a phone with or without country code). Everything else: exact text, case-insensitive. Invariant (tested): every value's pattern matches the value itself. |
| `find_private(text, patterns)` | `(pattern index, line number)` hits, never the text |
| `foreign_emails(text)` | line numbers with an e-mail outside the allowed example domains |

The same patterns feed `mask()` and the LangSmith anonymizer in [[core-tracing]], and the reversible `Masker` used by tailoring ([[Reversible masking]]). One list, three uses: commits, traces, prompts.

## The private values file (format only)

`jobhunt init` creates `data/private_values.txt` (gitignored) from `samples/private_values.example.txt` ([[core-setup]], [[samples-folder]]). The template has commented sections for names, e-mail addresses (including the git author e-mail), phone numbers, home address lines, salary in every format, online profiles, date of birth, and "anything else". Rules from the template: one value per line, no labels, case does not matter, prefer specific values (a common word would block ordinary commits), never passwords/API keys (those live only in `.env`) or government IDs.

## Gotchas

- The guard is only as good as the values file: an empty file means only the path and e-mail checks run.
- `git commit --no-verify` skips every hook (ADR-006 says: don't).
- Do not list the GitHub account the repo lives under as a private value: every link to the repo would be blocked (note in the template).
- The e-mail allow-list uses a plain "ends with" test on the domain, so subdomains of the example domains pass (as intended) — and so would any domain whose name merely ends in `example.com`.
- The guard opens each path relative to the repo root (pre-commit stashes unstaged edits first, so that is the staged content). Because of that, `tests/test_pii.py` writes its probe file inside `tests/` and deletes it afterwards.

## Tests

- [[Test suite#test_pii.py]]: loading rules, phone and salary spellings, `mask`, e-mail allow-list, the guard blocking a value without printing it, blocked paths, the trace anonymizer.

## Related

- [[Privacy model]]
- [[ADR-006-personal-data]]
- [[core-pii]]
- [[core-tracing]]
- [[data-private-values]]
- [[lib-pre-commit]]
- [[lib-ruff]]
- [[Safety model]]
