---
type: table
tags: [jobhunt/table, jobhunt/discover]
source: src/jobhunt/core/db.py
milestone: M1
aliases: [jobs]
---

# table-jobs

> **One row per job posting — facts only. Triage results, texts and attempts live in their own tables.**

Added by migration **2** (M1) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | TEXT PK | `<ats>:<token>:<job id>` or `<feed>:<id>` |
| `source` | TEXT NOT NULL | greenhouse, lever, ..., remotive, remoteok, jobicy, naukri |
| `external_id` | TEXT NOT NULL | id at the source |
| `company`, `title`, `location`, `url` | TEXT NOT NULL default `''` | as published |
| `ats` | TEXT | ATS hosting the application form, if known (`naukri` puts a job on the Naukri channel) |
| `board_token` | TEXT | board slug on that ATS |
| `ats_job_id` | TEXT | job id on that ATS |
| `posted_at` | TEXT NOT NULL default `''` | source's posting date |
| `first_seen` | TEXT NOT NULL | first discovered (UTC ISO) |
| `last_seen` | TEXT NOT NULL | refreshed **at most once a day** to limit writes |
| `first_run_id` | TEXT NOT NULL | discover run that found it ([[table-discover_runs]]) |

## Indexes

- `jobs_first_run` on `(first_run_id)` — "new in this run".
- `jobs_first_seen` on `(first_seen)` — newest first.

## Who reads / writes

- **Writes:** `JobsRepo.upsert_postings()` in [[core-jobs]], called from [[discover-nodes]]. An upsert (`ON CONFLICT DO UPDATE`, `COALESCE` for ATS fields): a retried fetch updates, never duplicates ([[Ch04-reliability]]).
- **Reads:** [[core-triage-store]] (candidates for triage), [[core-applications]] (joins for listings and the per-channel cap), [[core-attempts]] (`already_applied` by company + title), [[core-mail-store]] (companies you applied to), [[apply-nodes]], [[cli]] (`jobs`, `show`).

## Notes

- Postings stay out of graph state: nodes pass ids and read rows ([[ADR-011-postings-out-of-state]]).
- Referenced by FKs from [[table-job_texts]], [[table-triage]], [[table-applications]], [[table-attempts]], [[table-mail]], [[table-job_progress]].

## Related

- [[table-job_texts]]
- [[core-jobs]]
- [[Discover (graph)]]
- [[discover-nodes]]
- [[Domain database]]
- [[Test suite#test_jobs_repo.py]]
