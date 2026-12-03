---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/storage, jobhunt/apply]
source: src/jobhunt/core/applications.py
milestone: M3
aliases: [core/applications.py, jobhunt.core.applications, ApplicationStore, AlreadyOpen, Busy]
---

# core/applications.py

> **`ApplicationStore`: one row per application attempt, the lease that stops two processes running the same thread, and the console's queued decisions.**

## Purpose

The domain record of every application attempt. Each row in [[table-applications]] is paired with one LangGraph thread (`job:<id>:<n>`) in the [[Checkpoints database]]: the row is what you list and search, the thread is what runs. The store also hands out **leases**, so a scheduled run and your CLI never advance the same thread at once, and it keeps the [[table-resume_requests]] queue for decisions made while a thread was busy.

## Where it sits

- **Built by:** [[core-services]], on its **own connection** with SQLite's default `synchronous=FULL` (these rows record submits and must survive a power cut; contrast [[core-jobs]]).
- **Used by:** [[apply-driver]] (create, lease, update, prune), [[runner]] (candidates per channel, queued requests, waiting counts), [[web-app]] (overview, lists, job status, queueing), [[cli]] (`apps`, `apply --top`).
- **Calls:** only SQLite and `utc_now` from [[core-jobs]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `OPEN_STAGES` | const | `running`, `waiting` |
| `TERMINAL_STAGES` | const | `done`, `rejected`, `failed` |
| `LEASE_SECONDS` | const | 15 minutes |
| `CHANNEL_SQL` | const | SQL `CASE`: `naukri` for Naukri jobs, `portal` for every other site (the two daily caps) |
| `AlreadyOpen` | exception | the job already has a running or waiting attempt |
| `Busy` | exception | another process holds the lease (raised by the driver) |
| `lease_owner()` | function | `host:pid` |
| `.create(job_id, mode, graph_version)` | method | next attempt number, `thread_id`, stage `running`; an `IntegrityError` from the partial unique index becomes `AlreadyOpen` |
| `.take_lease(id, owner, seconds)` | method | one conditional `UPDATE`; true if the row is free, expired, or already ours |
| `.release_lease(id, owner)` | method | clears it only if we hold it |
| `.update(id, **fields)` | method | whitelist: stage, waiting_kind, waiting_since, outcome, decision_note, last_error |
| `.get` / `.get_with_job` | methods | one row; with the job's title, company, location, URL |
| `.listing(stages, limit)` | method | rows joined with job and triage verdict, newest first |
| `.opened_today()` / `.opened_today_by_channel()` | methods | today's starts, total or `{"naukri", "portal"}` |
| `.candidates(limit, channel)` | method | qualified jobs with no application, best fit first |
| `.job_status(job_id)` | method | `sent` (submitted, applied by you, or a confirmed attempt) and `open_id` |
| `.not_applied(limit)` | method | qualified + needs_me jobs with no application (the console list) |
| `.overview()` | method | postings, verdicts, not started, outcomes by latest attempt, progress stages, today's counts |
| `.stuck()` | method | `running` rows with a `last_error` (`jobhunt continue` material) |
| `.waiting_counts()` | method | waiting rows by `waiting_kind` |
| `.queue_request` / `.open_requests` / `.finish_request` | methods | the [[Resume requests queue]] |
| `.finished_before(cutoff)` | method | terminal rows older than the cutoff (`prune` deletes their checkpoints) |

## How it works

```mermaid
stateDiagram-v2
    [*] --> running: create (AlreadyOpen if one is open)
    running --> waiting: interrupt (waiting_kind)
    waiting --> running: decision resumes thread
    running --> done
    running --> rejected
    running --> failed
```

Every resume first calls `take_lease`. The `WHERE` clause decides atomically: the row is taken only if nobody holds it, the lease expired, or the caller already owns it. A crashed holder's lease simply runs out after 15 minutes. If the console cannot take the lease, it calls `queue_request`, and the daily run applies the request later.

## Design decisions

- [[ADR-018-thread-per-attempt]] — one thread per attempt, `job:<id>:<n>`.
- [[ADR-019-applications-table-leases]] — the table, the partial unique index and leases.
- [[ADR-040-web-console]] — queued decisions while a thread is busy.
- [[ADR-039-daily-runner]] — per-channel caps and candidates.

## Concepts used

[[Leases]] · [[Partial unique index]] · [[Threads]] · [[Application stages]] · [[Resume requests queue]]

## Libraries

[[lib-sqlite]] · [[lib-python-stdlib]] (`socket`, `os`, `threading`, `json`)

## Config and data

[[table-applications]] · [[table-resume_requests]] · reads [[table-jobs]], [[table-triage]], [[table-attempts]], [[table-job_progress]]; caps come from `[caps]` in [[config-settings]].

## Tests

[[Test suite#test_application.py]] (create, AlreadyOpen, leases) · [[Test suite#test_runner.py]] (candidates and queued requests) · [[Test suite#test_console.py]] (overview, job status).

## Gotchas

- `opened_today` counts every application, while the runner caps per channel with `opened_today_by_channel`; `apply --top` in [[cli]] still uses the total.
- `overview` counts **jobs** by their latest attempt, so a job tried twice counts once.
- The lock here is the store's own: this connection is separate from [[core-jobs]], and WAL lets them work side by side.

## Related

- [[apply-driver]]
- [[core-attempts]]
- [[table-applications]]
- [[Leases]]
- [[Application (graph)]]
- [[web-app]]
- [[pkg-core]]
