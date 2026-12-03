---
type: library
tags: [jobhunt/library, jobhunt/runtime]
source: .python-version, src/jobhunt/
milestone: M0
aliases: [Python standard library, stdlib, Python 3.12]
---

# lib-python-stdlib

> **The standard-library modules that carry real weight in jobhunt (CPython 3.12, uv-managed), and where each is used.**

| Module | What for | Where |
|---|---|---|
| `asyncio` | Event loop; `to_thread` for blocking work (SQLite, Gmail, model clients); `Semaphore` + `gather`; `wait_for` (a time limit per step) | most nodes, [[core-http]], [[core-budget]], [[core-models]], [[tracker-nodes]], [[runner]] |
| `sqlite3` | Domain DB, HTTP cache, stores | [[core-db]], [[core-http]], [[core-jobs]], [[core-attempts]], [[core-applications]], [[core-mail-store]], [[core-triage-store]], [[core-budget]] |
| `tomllib` | Read `settings.toml` / `preferences.toml` / `models.toml` and `facts.toml` | [[core-settings]], [[answers-facts]] |
| `hashlib` (sha256) | Content-addressed artifacts, approval packet hash, answer-bank keys, triage cache keys and rules version, asset version | [[tailor-resume]], [[tailor-nodes]], [[apply-nodes]], [[apply-submit]], [[answers-bank]], [[triage-nodes]], [[triage-rules]], [[web-app]] |
| `zlib` | Compress cached HTTP bodies (~8x) | [[core-http]] |
| `threading` | `Lock` in every store; `local()` for one Gmail client per thread | core stores, [[core-gmail]] |
| `msvcrt` / `fcntl` | Cross-process browser `FileLock` (Windows / POSIX) | [[core-browser]] |
| `subprocess`, `socket` | Start the automation Chrome, probe the CDP port; PowerShell toast | [[core-browser]], [[core-notify]], [[cli]] |
| `secrets` | Console CSRF token, `compare_digest` | [[web-app]] |
| `uuid` | Run ids (`uuid4`); stable eval example ids (`uuid5`) | [[discover-nodes]], [[triage-nodes]], [[tracker-nodes]], [[evals-harness]] |
| `difflib` | The résumé diff | [[tailor-nodes]] |
| `email.utils`, `html`, `base64` | Parse senders; unescape HTML; decode Gmail bodies | [[tracker-rules]], [[discover-sources-text]], [[core-gmail]] |
| `datetime`, `calendar` | Notice periods and start dates | [[answers-dates]] |
| `operator.add` | Append reducers in graph state | every `*-state` module |
| `json`, `re`, `dataclasses`, `functools.lru_cache`, `importlib`, `webbrowser` | Data, rules, services, cached profiles, `doctor`/`diagrams`, `console --open` | throughout |

## Gotchas
- Windows: asyncio subprocesses need the Proactor loop ([[ADR-005-async-first]]). The project never sets a loop policy (deprecated in Python 3.14).
- Blocking calls on the loop are flagged by `langgraph dev` and ruff's `ASYNC` rules.

## Related
- [[lib-sqlite]]
- [[lib-uv]]
- [[Content-addressed artifacts]]
- [[Approval packet hash]]
- [[Ch04-reliability]]
