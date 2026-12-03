---
type: table
tags: [jobhunt/table, jobhunt/discover]
source: src/jobhunt/core/db.py
milestone: M1
aliases: [source_runs, source health table]
---

# table-source_runs

> **Source health: one row per source per discover run. A failed fetch is a row with status `error`, never a silent "no jobs".**

Added by migration **2** (M1) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `run_id` | TEXT NOT NULL, FK → [[table-discover_runs]] | the run |
| `source_id` | TEXT NOT NULL | `greenhouse:acme`, `feed:remotive`, ... |
| `round` | INTEGER NOT NULL | 0 = known sources, 1 = probes of newly found boards |
| `status` | TEXT, CHECK `ok` / `empty` / `not_found` / `error` | outcome |
| `jobs_seen` | INTEGER NOT NULL default 0 | postings returned |
| `jobs_new` | INTEGER NOT NULL default 0 | postings first seen in this run |
| `error` | TEXT | error text (status `error`) |
| `duration_ms` | INTEGER | fetch time |

## Keys

- **PK `(run_id, source_id)`**; written with `INSERT OR REPLACE`, so a retried round overwrites its row.

## Who reads / writes

- **Writes:** `JobsRepo.record_round()` in [[core-jobs]], from [[discover-nodes]] after each fan-out round (the same call updates [[table-boards]] health).
- **Reads:** `source_runs(run_id)` for the per-source report of `jobhunt discover` ([[cli]]).

## Why

[[Send fan-out]] over dozens of sources: one failing board must neither crash the run nor vanish. Errors
are returned as data by the source nodes and recorded here ([[ADR-012-fan-out-failures]], [[Errors as data]]).

## Related

- [[Source health]]
- [[table-discover_runs]]
- [[table-boards]]
- [[ADR-012-fan-out-failures]]
- [[discover-nodes]]
- [[Ch03-parallelism]]
