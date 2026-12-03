---
type: runbook
tags: [jobhunt/operations, jobhunt/runbook]
source: README.md, .env.example, src/jobhunt/core/setup.py
milestone: M0
aliases: [Setup, Install]
---

# Runbook - first-time setup

> **From a fresh clone to a passing `jobhunt doctor`: uv environment, `init`, your private data files, and a first dry run.**

## Steps

1. **Install uv** and clone the repo. Python and packages come only from uv's `.venv` — never system Python ([[ADR-004-own-environment]], [[Env isolation]]).
2. `uv sync` — creates `.venv` from `uv.lock`.
3. `uv run jobhunt init` — creates `data/`, `state/`, `.env` and starter files from `samples/`. It never overwrites.
4. **Fill `.env`**: `OPENAI_API_KEY`; optionally `JOBHUNT_TRACING` and `LANGSMITH_API_KEY` ([[env-file]]). `JOBHUNT_HOME` can move the project root.
5. **Fill the data files** (they stay out of git):
   - [[data-profile]] — skills and experience used by triage (masked before any LLM).
   - [[data-facts]] — the only source for sensitive answers.
   - [[data-resume-source]], [[data-projects]] — the master résumé and project pool.
   - [[data-private-values]] — values masked everywhere ([[Reversible masking]]).
   - [[data-boards]] — boards to watch, e.g. `greenhouse:acme`.
   - optional [[data-preferences]] — your own gate overrides.
6. `uv run pre-commit install` — the PII guard blocks private values from commits ([[Pre-commit and PII guard]]).
7. `uv run jobhunt doctor` — fix anything red.
8. If doctor's browser or CDP check is red, follow its hint (forms are filled in Chrome; Naukri needs the automation Chrome on :9222, [[Launch vs attach]]).
9. First run, dry: `jobhunt discover`, `jobhunt triage`, `jobhunt jobs --status qualified`, then `jobhunt apply --top 1`.

## Safety notes

- `[submit] enabled` is `false` by default; nothing can be sent until [[Runbook - live submit]].
- Keep `data/`, `state/` and `.env` out of any share or screenshot.
- Optional next: [[Runbook - Gmail login]], [[Runbook - scheduling]].

## Related

- [[Operations MOC]]
- [[CLI reference#jobhunt init]]
- [[CLI reference#jobhunt doctor]]
- [[data-folder]]
- [[Privacy model]]
- [[lib-uv]]
