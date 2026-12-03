---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage]
source: src/jobhunt/core/jobs.py
milestone: M1
aliases: [core/jobs.py, jobhunt.core.jobs, JobsRepo, utc_now, upsert_postings]
---

# core/jobs.py

> **`JobsRepo`: domain-DB access for discovered postings, their descriptions, the board registry, discover runs and per-source health. Writes are idempotent, so a retried node can write twice safely.**

## Purpose

The discover graph's record. Every fetch persists its postings here (in the map step, not in graph state, [[ADR-011-postings-out-of-state]]); every board's result updates the [[Board registry]] and its failure streak ([[Source health]]). Methods are synchronous and lock-guarded; async nodes call them through `asyncio.to_thread` ([[ADR-005-async-first]]).

It also defines `utc_now()`, the timestamp format (`YYYY-MM-DDTHH:MM:SSZ`) used across the whole domain DB.

## Where it sits

- **Built by:** [[core-services]] on its own connection (`synchronous=NORMAL`); [[core-triage-store]] shares that connection and lock.
- **Used by:** [[discover-nodes]] and [[discover-registry]] (runs, boards, postings, health), [[triage-nodes]] (via the triage store), [[cli]] (`jobs`, `boards`), [[answers-bank]]; `utc_now` by [[core-applications]], [[core-attempts]], [[core-mail-store]], [[runner]], [[web-app]], [[evals-harness]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `HEALTHY` | const | `("ok", "empty")`: results that reset a board's failure streak |
| `RETIRE_AFTER_NOT_FOUND` | const | 3: a *discovered* board missing 3 runs in a row is retired |
| `utc_now()` | function | the project's UTC timestamp string |
| `token_norm(token)` | function | lower-cased, stripped board token (de-duplication key) |
| `JobsRepo(conn, *, now=utc_now)` | class | sets `PRAGMA synchronous=NORMAL`; `now` injectable |
| `.conn`, `.lock` | properties | shared with [[core-triage-store]] |
| `.start_run` / `.finish_run` / `.last_run` | methods | [[table-discover_runs]] |
| `.sync_curated(boards)` | method | make curated rows match `data/boards.json` (added, re-activated, removed) |
| `.active_boards()` | method | boards to sweep |
| `.known_board_keys(reject_retry_days)` | method | boards that need no probe: active, or rejected recently |
| `.boards_overview()` | method | every board with status and streak (`jobhunt boards`) |
| `.upsert_postings(postings, run_id)` | method | insert new, refresh known; returns `(seen, new)` |
| `.job_text(id)` / `.text_lengths(ids)` | methods | read descriptions; lengths in chunks of 500 ids |
| `.new_job_texts(run_id, hints)` | method | URL + JD of jobs new in this run that mention any hint (cheap SQL pre-filter for board-link extraction) |
| `.recent_jobs(limit, run_id=None)` / `.count_jobs()` | methods | listings for `jobhunt jobs` |
| `.record_round(run_id, round_no, results)` | method | one [[table-source_runs]] row per source; board status and streak updates; candidates become active or rejected |
| `.source_runs(run_id)` | method | one run's health rows |

## How it works

`upsert_postings` is one `INSERT ... ON CONFLICT(id) DO UPDATE ... WHERE ... RETURNING first_run_id` per posting. The `WHERE` makes a known posting a **no-op** unless something changed or its `last_seen` is from an earlier day, so a second run on the same day writes almost nothing. A posting is "new" when the returned `first_run_id` is this run's. The description goes to [[table-job_texts]] and is only ever replaced by a **longer** one (a list endpoint may carry only a snippet).

`record_round` treats a probe candidate by its result: ≥ 1 posting → discovered + active; empty or not found → rejected (probed again after `reject_retry_days`); error → nothing, probed again next run.

## Design decisions

- [[ADR-011-postings-out-of-state]] — postings persisted in the map step; descriptions in their own table.
- [[ADR-012-fan-out-failures]] — a failed fetch is a health row, never silently "no jobs".
- [[ADR-013-board-registry]] — curated + discovered boards, streaks, retirement.
- [[ADR-009-sqlite]] — `synchronous=NORMAL` here, `FULL` where submits are recorded.

## Concepts used

[[Board registry]] · [[Source health]] · [[Errors as data]] · [[Send fan-out]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`sqlite3`, `threading`, `datetime`)

## Config and data

[[table-jobs]] · [[table-job_texts]] · [[table-boards]] · [[table-discover_runs]] · [[table-source_runs]] · [[data-boards]] (curated list) · `[discover] reject_retry_days` in [[config-settings]].

## Tests

[[Test suite#test_jobs_repo.py]] — new counted once, a JD never shortened, an unchanged posting touched at most once a day, curated sync, candidates verified or rejected, fail streak and retirement. Also [[Test suite#test_discover_graph.py]].

## Gotchas

- **`synchronous=NORMAL`**: a commit no longer waits ~0.1 s for the disk on Windows. A power cut may lose the last commits but cannot corrupt the file, and everything here can be fetched again. Submit records use a separate `FULL` connection.
- **Idempotent writes** are what make the graph's `RetryPolicy` safe on a node that already wrote ([[Ch04-reliability]]).
- A curated board removed from `boards.json` is **deleted**; one that was first discovered and is now listed becomes curated.
- SQLite's variable limit: id lists are queried in chunks of 500.

## Related

- [[core-triage-store]]
- [[core-db]]
- [[discover-nodes]]
- [[discover-registry]]
- [[Board registry]]
- [[Source health]]
- [[Discover (graph)]]
- [[pkg-core]]
