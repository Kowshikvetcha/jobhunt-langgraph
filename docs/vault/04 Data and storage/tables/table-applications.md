---
type: table
tags: [jobhunt/table, jobhunt/apply]
source: src/jobhunt/core/db.py
milestone: M3
aliases: [applications]
---

# table-applications

> **One row per application attempt (= one LangGraph thread): what you list and search, while the thread in `checkpoints.db` is what runs.**

Added by migration **4** (M3) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER PK | the number you type (`jobhunt approve 7`) |
| `job_id` | TEXT NOT NULL, FK → jobs | the job |
| `attempt` | INTEGER NOT NULL | 1, 2, ... per job |
| `thread_id` | TEXT NOT NULL **UNIQUE** | `job:<job id>:<attempt>` ([[ADR-018-thread-per-attempt]]) |
| `mode` | TEXT, CHECK `dry_run` / `live` | fixed at start; only `live` threads can ever submit |
| `stage` | TEXT, CHECK `running` / `waiting` / `done` / `rejected` / `failed` | [[Application stages]] |
| `waiting_kind` | TEXT | what it waits for, e.g. `review`, `approve` (copied from the interrupt) |
| `waiting_since` | TEXT | when it paused |
| `outcome` | TEXT | final status, e.g. `approved_dry_run`, `submit_disabled` |
| `decision_note` | TEXT | your note on approve / reject |
| `last_error` | TEXT | set when a run stopped on an error (`jobhunt continue` resumes) |
| `graph_version` | TEXT NOT NULL | `GRAPH_VERSION` the thread was started with |
| `lease_owner`, `lease_until` | TEXT | who is advancing the thread now, and until when ([[Leases]]) |
| `created_at`, `updated_at` | TEXT NOT NULL | timestamps |

## Keys and indexes

- `UNIQUE (job_id, attempt)` and `UNIQUE thread_id`.
- **`applications_one_open`** — `UNIQUE (job_id) WHERE stage IN ('running','waiting')`: at most one open attempt per job; a second `apply` fails with `AlreadyOpen` ([[Partial unique index]]).
- `applications_stage` on `(stage)`.

## Who reads / writes

- **Writes:** [[core-applications]] `ApplicationStore` — `create`, `take_lease` (conditional UPDATE, 15 min), `release_lease`, `update`; called from [[apply-driver]] (which mirrors `aget_state` into `stage` / `waiting_kind` after every run).
- **Reads:** `listing`, `get_with_job`, `candidates` (best fit first, within `[caps]`), `opened_today_by_channel`, `stuck`, `waiting_counts`, `overview`, `job_status`, `finished_before` (prune) — used by [[cli]] (`pending`, `review`, `threads`, `apply`), [[runner]] and [[web-app]]. [[core-mail-store]] matches mail to applications.

## Why

`jobhunt pending` is one SQL query and never opens a thread; leases stop the daily run and your CLI from
advancing the same thread at once ([[ADR-019-applications-table-leases]]).

## Related

- [[Checkpoints database]]
- [[core-applications]]
- [[apply-driver]]
- [[table-attempts]]
- [[table-resume_requests]]
- [[Leases]]
- [[Test suite#test_application.py]]
