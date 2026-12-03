---
type: table
tags: [jobhunt/table, jobhunt/discover]
source: src/jobhunt/core/db.py
milestone: M1
aliases: [job_texts]
---

# table-job_texts

> **Job descriptions (plain text), kept apart from `jobs` so that refreshing a job row stays cheap.**

Added by migration **2** (M1) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `job_id` | TEXT PK, FK → `jobs(id)` **ON DELETE CASCADE** | the job |
| `jd` | TEXT NOT NULL | the description as plain text |

## Indexes

Primary key only.

## Why a separate table

Every discover run touches every job row (`last_seen`), and SQLite rewrites a whole row on update. With
~7 KB of JD text inside each row that was ~135 MB of writes per run (measured in M1: ~30 s of commits).
Split out, a re-seen job is a ~300-byte update, and a JD is written only when new **or longer** than the
stored one ([[Ch04-reliability]]).

## Who reads / writes

- **Writes:** [[core-jobs]] during `upsert_postings` (discover, when the source returns a description); `TriageStore.set_job_text()` in [[core-triage-store]] when triage's `fetch_jd` node fetches a missing one ([[triage-nodes]]).
- **Reads:** `text_lengths` / `new_job_texts` ([[discover-nodes]], [[discover-registry]] — links to new ATS boards are found in new texts), `jobs_with_text` / `ids_without_text` ([[triage-nodes]], [[cli]] `show`), the tailor and answers via the triage store.

## Related

- [[table-jobs]]
- [[core-jobs]]
- [[core-triage-store]]
- [[Board registry]]
- [[Domain database]]
- [[Ch04-reliability]]
