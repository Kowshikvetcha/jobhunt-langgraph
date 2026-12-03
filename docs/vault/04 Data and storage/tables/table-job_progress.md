---
type: table
tags: [jobhunt/table, jobhunt/tracker]
source: src/jobhunt/core/db.py
milestone: M8
aliases: [job_progress]
---

# table-job_progress

> **Where each job you applied to stands, according to its mail. Moves forward only; a rejection ends it.**

Added by migration **6** (M8) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `job_id` | TEXT PK, FK → jobs | the job |
| `stage` | TEXT NOT NULL | `applied` < `confirmation` < `assessment` < `interview` < `offer`; `rejection` ends it (`STAGES` / `RANK` in `core/mail_store.py`) |
| `stage_at` | TEXT NOT NULL | when the mail that set it **arrived** |
| `mail_id` | TEXT, FK → [[table-mail]] | that mail |
| `updated_at` | TEXT NOT NULL | last write |

## Indexes

Primary key only.

## Who reads / writes

- **Writes:** `MailStore.advance(job_id, stage, stage_at, mail_id)` in [[core-mail-store]] — returns whether it moved; a stage that is not later than the current one is ignored. Called from [[tracker-nodes]], and from [[cli]] / [[web-app]] when you link a mail by hand.
- **Reads:** `progress()` for `jobhunt progress` ([[cli]]) and the console's progress page ([[web-app]]); `ApplicationStore.overview()` counts per stage ([[core-applications]]).

## Why forward-only

Mail arrives out of order and gets re-read; a monotonic stage makes the update idempotent — re-processing an
old confirmation never undoes an interview ([[Job progress stages]]).

## Related

- [[Job progress stages]]
- [[table-mail]]
- [[core-mail-store]]
- [[Tracker (graph)]]
- [[CLI reference#jobhunt progress]]
- [[Domain database]]
