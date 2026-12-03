---
type: package
tags: [jobhunt/package, jobhunt/core]
source: src/jobhunt/core/
milestone: M0
aliases: [core, jobhunt.core, core package]
---

# core/

> **The shared foundation every graph, the CLI, the runner and the console stand on: settings, environment, models, storage, HTTP, browser, Gmail, privacy and tracing. No LangGraph graph lives here.**

## Place in the system

`core` is the bottom layer. Graph packages (discover, triage, apply, answers, tailor, tracker) and the entry points ([[cli]], [[runner]], [[web-app]], [[evals-harness]]) import it; it imports nothing from them, with one exception: [[core-gmail]] borrows `html_to_text` from [[discover-sources-text]]. Everything a node needs at run time comes in through one `Services` object built by [[core-services]] and placed in the graph's [[Runtime context]] by [[core-context]] ([[Dependency injection]]).

## Modules

| Module | Milestone | Role |
|---|---|---|
| [[core-settings]] | M0 | typed `config/settings.toml` + `data/preferences.toml` overrides |
| [[core-env]] | M0 | loads the project `.env` only; removes inherited variables that would change behaviour |
| [[core-models]] | M0 | model roles → configured chat models ([[init_chat_model]]) |
| [[core-budget]] | M0 | per-run and per-day LLM spending caps, usage records |
| [[core-pii]] | M0 | private-value patterns, masking, reversible `Masker` |
| [[core-tracing]] | M0 | LangSmith tracing only through an anonymizer |
| [[core-db]] | M1 | domain database connection, WAL, numbered migrations |
| [[core-jobs]] | M1 | `JobsRepo`: postings, descriptions, boards, discover runs |
| [[core-http]] | M1 | async HTTP with per-host throttle and SQLite cache |
| [[core-triage-store]] | M2 | triage candidates and verdict rows |
| [[core-applications]] | M3 | one row per attempt, leases, queued console decisions |
| [[core-browser]] | M6a | Playwright page behind a cross-process lock; launch or attach; snapshots |
| [[core-attempts]] | M6b | the fail-closed live-submit record and used security codes |
| [[core-gmail]] | M6b | read-only Gmail: security codes, receipts, tracker reads, login |
| [[core-mail-store]] | M8 | tracker mail, runs, job progress |
| [[core-notify]] | M9 | Windows toast at the end of the daily run |
| [[core-setup]] | M9 | first-time setup checks and starter files |
| [[core-services]] | M0+ | builds the `Services` bundle every entry point shares |
| [[core-context]] | M1+ | the per-run context object handed to graphs |
| `__init__.py` | — | empty |

## Dependencies between modules

```mermaid
flowchart TD
    services[services] --> env & settings & db & models & budget & jobs
    services --> triage_store & applications & browser & attempts & gmail & mail_store
    context[context] --> services & http
    budget --> models
    tracing --> pii & settings
    gmail --> attempts
    gmail -.-> text[discover.sources.text]
    browser --> settings
    http --> settings
    applications --> jobs
    attempts --> jobs
    mail_store --> jobs
    triage_store --> jobs
```

`jobs` supplies `utc_now` to the stores. `db`, `env`, `models`, `pii`, `notify` and `setup` import no other core module.

## Patterns that run through the package

- **Plain SQL stores, one lock per connection.** Each store has its own connection to the [[Domain database]]. `TriageStore` shares `JobsRepo`'s connection and lock. The submit-critical stores (applications, attempts) keep `synchronous=FULL`. See [[ADR-009-sqlite]].
- **Synchronous I/O off the event loop.** SQLite and the Google client are called through `asyncio.to_thread` ([[ADR-005-async-first]]).
- **Errors that say what to do.** `TransientHTTPError` is retried by the graph, `AlreadyOpen` / `Busy` / `AttemptBlocked` / `BrowserBusy` name the thing in the way, and Gmail errors propagate ([[Errors as data]], [[Fail closed]]).
- **Privacy at the edge.** Private values are masked before tracing and before LLM calls ([[Privacy model]]).

## Design decisions

[[ADR-004-own-environment]] · [[ADR-006-personal-data]] · [[ADR-007-tracing]] · [[ADR-008-llm-budget]] · [[ADR-009-sqlite]] · [[ADR-010-http-client]] · [[ADR-019-applications-table-leases]] · [[ADR-028-browser-layer]] · [[ADR-030-live-submit-protocol]] · [[ADR-031-gmail-security-codes]]

## Tests

[[Test suite#test_core.py]] · [[Test suite#test_http.py]] · [[Test suite#test_jobs_repo.py]] · [[Test suite#test_attempts.py]] · [[Test suite#test_application.py]] · [[Test suite#test_pii.py]] · [[Test suite#test_setup.py]] · [[Test suite#test_gmail_login.py]]

## Related

- [[Code MOC]]
- [[System architecture]]
- [[Storage MOC]]
- [[core-services]]
- [[Dependency injection]]
- [[Repository layout]]
