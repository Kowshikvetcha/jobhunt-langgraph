---
type: table
tags: [jobhunt/table, jobhunt/discover]
source: src/jobhunt/core/db.py
milestone: M1
aliases: [discover_runs]
---

# table-discover_runs

> **One row per discover run: when it started, when it finished, and a JSON summary.**

Added by migration **2** (M1) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `run_id` | TEXT PK | the run's id (also stamped on [[table-jobs]] `first_run_id`) |
| `started_at` | TEXT NOT NULL | UTC ISO |
| `finished_at` | TEXT | NULL while running, or if the run crashed |
| `summary` | TEXT | JSON from the `finish` node: `sources`, counts per status (`ok`, `empty`, `not_found`, `error`), `jobs_seen`, `jobs_new`, `probed`, `discovered` boards, `errors` (source + message) |

## Indexes

Primary key only.

## Who reads / writes

- **Writes:** `JobsRepo.start_run()` / `finish_run()` in [[core-jobs]], called by the first and last nodes of the [[Discover (graph)]] ([[discover-nodes]]).
- **Reads:** `last_run()` for `jobhunt discover` / `jobhunt jobs` output in [[cli]]; joined by [[table-source_runs]] (FK `run_id`).

## Notes

- A run with `finished_at IS NULL` is a visible sign of a crash — nothing is silently lost ([[Errors as data]]).
- Same pattern for the other graphs: [[table-triage_runs]], [[table-mail_runs]].

## Related

- [[table-source_runs]]
- [[table-jobs]]
- [[core-jobs]]
- [[discover-nodes]]
- [[Discover (graph)]]
- [[Domain database]]
