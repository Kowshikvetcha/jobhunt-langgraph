---
type: overview
tags: [jobhunt/overview, jobhunt/privacy]
source: README.md, scripts/pii_guard.py, src/jobhunt/core/pii.py, src/jobhunt/core/tracing.py, src/jobhunt/core/env.py
milestone: M0
aliases: [Privacy, Personal data, Data boundary]
---

# Privacy model

> **The repo is public; the person using it is not. Personal data lives only in gitignored `data/`, `state/` and `.env`, and every path that could leak it — git, traces, prompts, mail — has its own guard.**

## The boundary

| In git (public) | Never in git (gitignored) |
|---|---|
| code, `config/*.toml` with neutral defaults | `data/` — profile, master résumé, projects, preferences, facts, private values, Gmail client + token |
| `samples/` — fictional profile, résumé, JD, eval sets | `state/` — every database, artifacts, logs, run status |
| docs, this vault | `.env` — API keys, tracing switch |

`data/*.toml` override `config/*.toml` key by key ([[core-settings]], [[config-settings]]). Decision: [[ADR-006-personal-data]].

## Six guards

| Path a leak could take | Guard | Where |
|---|---|---|
| **A commit** | pre-commit hook rejects staged files under `data/`/`state/`, `.env*` (except `.env.example`), any value listed in `data/private_values.txt` (numbers match in any spelling; phones on their last 10 digits) and e-mail addresses outside `example.com/.org/.net`. It never prints the value. | [[Pre-commit and PII guard]], [[core-pii]], [[data-private-values]] |
| **A LangSmith trace** | tracing only through an anonymizer built from the same list (plus any e-mail address); turned on by `JOBHUNT_TRACING=true`, never by `LANGSMITH_TRACING` (that would trace unmasked) | [[core-tracing]], [[LangSmith tracing]], [[ADR-007-tracing]] |
| **Inherited environment** | only the project's own `.env` is read; provider/tracing variables inherited from the system are removed | [[core-env]], [[Env isolation]], [[ADR-004-own-environment]] |
| **A triage prompt** | the profile is minimised (no contact details, no confirmed answers) and masked: private values → `[redacted]` | [[triage-profile]], [[Profile minimisation]], [[ADR-016-profile-minimisation]] |
| **A rewrite prompt** | text an LLM rewrites (the résumé) is sent with numbered placeholders `[private-N]` and restored locally; the résumé header is never sent | [[tailor-resume]], [[Reversible masking]], [[ADR-027-reversible-masking]] |
| **Mail** | metadata first (sender, subject, snippet); ignored mail's body never downloaded; bodies of job mail read by the classify task itself, masked (private values, every address, phone numbers), never in state or traces; only a short quote stored | [[tracker-nodes]], [[tracker-prompts]], [[ADR-038-mail-privacy]] |

## What never goes to an LLM

- `data/facts.toml` — confirmed answers are applied by rules in code ([[answers-resolvers]], [[Facts file]]).
- Legal, salary and self-identification questions ([[ADR-022-facts-and-sensitive-answers]]).
- Job descriptions and mail bodies stay out of graph state (so out of checkpoints and traces) ([[ADR-011-postings-out-of-state]]).
- The form agent's message history (full of page text) is never saved: `checkpointer=False` ([[Form agent]]).

## Tests, evals and Studio

- Tests run in a throwaway project home (`JOBHUNT_HOME`) and never read `data/` ([[Test fakes and fixtures]]).
- Evaluation sets are fictional, with `example.com` addresses ([[ADR-041-evaluations]], [[samples-folder]]).
- Runs started from Studio are traced by the dev server itself, not through the anonymizer — use Studio with the synthetic data in `samples/` ([[Runbook - Studio and debugging]]).

## Known limits (from the project's own notes)

- The guard is only as good as `data/private_values.txt`: fill it in.
- `git commit --no-verify` bypasses hooks — don't.
- The tracker's masked excerpts can still contain a recruiter's name; a local model would remove that.

## Related

- [[Safety model]]
- [[Pre-commit and PII guard]]
- [[data-private-values]]
- [[env-file]]
- [[data-folder]]
- [[ADR-006-personal-data]]
- [[Reversible masking]]
- [[Ch02-tooling]]
