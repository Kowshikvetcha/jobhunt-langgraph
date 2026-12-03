---
type: module
tags: [jobhunt/module, jobhunt/core]
source: src/jobhunt/core/services.py
milestone: M0
aliases: [core/services.py, jobhunt.core.services, Services, build_services, default_services]
---

# core/services.py

> **`Services`: the bundle of long-lived dependencies a node needs (settings, models, budget, stores, browser, Gmail), built once from config and passed to graphs through the runtime context.**

## Purpose

The composition root of the project. `build_services()` isolates the environment, loads settings, opens the domain database (several connections on purpose), and constructs every store and client. The result travels in `AppContext.services`; tests build their own `Services` with fakes instead ([[Dependency injection]]).

## Where it sits

- **Called by:** [[cli]] (`default_services()` in every command), [[web-app]] (`create_app` default), [[core-context]] (`adefault_services` fallback for Studio and bare runs).
- **Calls:** [[core-env]], [[core-settings]], [[core-db]], [[core-models]], [[core-budget]], [[core-jobs]], [[core-triage-store]], [[core-applications]], [[core-browser]], [[core-attempts]], [[core-gmail]], [[core-mail-store]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `Services` | dataclass | `settings`, `models`, `budget`, and optional `jobs`, `triage`, `applications`, `browser`, `attempts`, `gmail`, `mail`, `env` |
| `gmail_token(settings)` | function | `[gmail] token_path`; a relative path is read from the project root (the scheduled task starts elsewhere) |
| `build_services()` | function | builds everything (below) |
| `default_services()` | function | `functools.cache`d `build_services()`: one per process |
| `adefault_services()` | async function | the same, off the event loop (`asyncio.to_thread`) |

## How it works

```mermaid
flowchart TB
    R["project_root()"] --> E["activate_project_env(root)<br/>(first: before any client)"]
    E --> S["load_settings(root)"]
    S --> C1["conn 1: open_domain_db → BudgetTracker"]
    S --> C2["conn 2: JobsRepo (synchronous=NORMAL)<br/>→ TriageStore shares it"]
    S --> C3["conn 3: ApplicationStore (FULL)"]
    S --> C4["conn 4: AttemptStore (FULL)"]
    S --> C5["conn 5: MailStore"]
    S --> M["ModelRegistry(parse_models_config)"]
    S --> B["BrowserProvider(browser settings, browser.lock, chrome_command)"]
    S --> G["GmailReader(token) — only if token_path set"]
```

Each store owns its connection and its lock; WAL lets them work side by side. `JobsRepo` relaxes durability to `synchronous=NORMAL` (re-fetchable data), so the stores that record submits get **their own** connection with SQLite's default `FULL`.

## Design decisions

- [[ADR-009-sqlite]] — SQLite everywhere; separate connections with WAL.
- [[ADR-030-live-submit-protocol]] — attempts on their own `synchronous=FULL` connection.
- [[ADR-028-browser-layer]] — the browser is an injected provider.
- [[ADR-031-gmail-security-codes]] / [[ADR-042-gmail-login]] — `gmail` is `None` without a token; relative token paths.

## Concepts used

[[Dependency injection]] · [[Runtime context]] · [[Env isolation]] · [[Launch vs attach]]

## Libraries

[[lib-python-stdlib]] (`functools.cache`, `dataclasses`, `asyncio`) · [[lib-sqlite]]

## Config and data

[[config-settings]], [[data-preferences]], [[config-models]], [[env-file]]; opens the [[Domain database]]; `[gmail] token_path` → [[data-gmail-credentials]].

## Tests

[[Test suite#test_gmail_login.py]] (`gmail_token` reads a relative path from the root); [[Test suite#test_live_models.py]] uses `build_services()`; nearly every other test builds a `Services` with fakes via `tests/conftest.py` ([[Test fakes and fixtures]]).

## Gotchas

- **Three kinds of data a node can see** (LEARN): state (checkpointed, changes every step), context (per-run dependencies, not checkpointed), config (thread id, recursion limit, callbacks). `Services` lives in the context.
- `default_services()` is cached per process: a settings change needs a new process (restart the console).
- Building services reads files and opens SQLite: async callers use `adefault_services()`.

## Related

- [[core-context]]
- [[core-settings]]
- [[core-env]]
- [[Dependency injection]]
- [[cli]]
- [[web-app]]
- [[pkg-core]]
