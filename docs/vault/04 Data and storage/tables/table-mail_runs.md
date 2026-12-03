---
type: table
tags: [jobhunt/table, jobhunt/tracker]
source: src/jobhunt/core/db.py
milestone: M8
aliases: [mail_runs]
---

# table-mail_runs

> **One row per tracker run, including the time window it read — the next run starts where the last one ended.**

Added by migration **6** (M8) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `run_id` | TEXT PK | the run |
| `started_at` | TEXT NOT NULL | UTC ISO |
| `finished_at` | TEXT | NULL while running / after a crash |
| `since_epoch` | INTEGER NOT NULL | read mail received after this |
| `until_epoch` | INTEGER | the newest mail read: **the next run's start** |
| `summary` | TEXT | JSON: `fetched`, `ignored`, `sorted`, `unclassified`, `still_pending`, `matched`, `unmatched`, `moved` (progress changes), ... |

## Indexes

Primary key only.

## Who reads / writes

- **Writes:** `MailStore.start_run()` / `finish_run()` in [[core-mail-store]], from [[tracker-nodes]].
- **Reads:** `cursor()` — `MAX(until_epoch)` over finished runs; the first run uses `[tracker] lookback_days` instead. `last_run()` (newest finished run) for the tracker row of `jobhunt doctor` ([[cli]]).

## Why a cursor

At most `[tracker] max_messages` are read per run, oldest first; storing the newest time read lets the rest
wait for the next run without gaps or re-reading.

## Related

- [[table-mail]]
- [[table-job_progress]]
- [[core-mail-store]]
- [[Tracker (graph)]]
- [[config-settings]]
- [[Domain database]]
