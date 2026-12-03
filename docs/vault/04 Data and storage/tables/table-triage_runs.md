---
type: table
tags: [jobhunt/table, jobhunt/triage]
source: src/jobhunt/core/db.py
milestone: M2
aliases: [triage_runs]
---

# table-triage_runs

> **One row per triage run: start, finish, and a JSON summary of the verdicts and spend.**

Added by migration **3** (M2) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `run_id` | TEXT PK | the run's id (stamped on [[table-triage]] rows) |
| `started_at` | TEXT NOT NULL | UTC ISO |
| `finished_at` | TEXT | NULL while running / after a crash |
| `summary` | TEXT | JSON: `considered`, `llm_candidates`, `assessed`, `judged`, counts per verdict (`qualified`, `needs_me`, `skipped`, `pending`), `spent_usd` |

## Indexes

Primary key only.

## Who reads / writes

- **Writes:** `TriageStore.start_run()` / `finish_run()` in [[core-triage-store]], from [[triage-nodes]].
- **Reads:** nothing in the app reads it back today; it is the audit trail of runs (inspect with any SQLite browser).

## Related

- [[table-triage]]
- [[table-discover_runs]]
- [[table-mail_runs]]
- [[core-triage-store]]
- [[Triage (graph)]]
- [[Domain database]]
