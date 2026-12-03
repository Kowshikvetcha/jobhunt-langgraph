---
type: table
tags: [jobhunt/table, jobhunt/web]
source: src/jobhunt/core/db.py
milestone: M9
aliases: [resume_requests]
---

# table-resume_requests

> **Decisions you made in the console while another process held the thread's lease; the daily run applies them when it is done.**

Added by migration **7** (M9) in [[Schema migrations]]. Lives in the [[Domain database]].

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER PK | request id |
| `application_id` | INTEGER NOT NULL, FK → [[table-applications]] | the thread |
| `kind` | TEXT, CHECK `decide` / `answer` / `handoff` / `sent` | which resume |
| `payload` | TEXT NOT NULL | JSON: the decision and its fields |
| `created_at` | TEXT NOT NULL | queued at |
| `done_at` | TEXT | NULL = still open |
| `result` | TEXT | what applying it did |

## Indexes

- `resume_requests_open` on `(done_at)` — "open requests" is `WHERE done_at IS NULL`.

## Who reads / writes

- **Writes:** `ApplicationStore.queue_request()` in [[core-applications]], from [[web-app]] when the thread is busy (leased); `finish_request()` from [[runner]].
- **Reads:** `open_requests()` — the `requests` step of the [[Daily run]] ([[runner]]) and the console (shows "queued").

## Rule

A **live approval is never queued**: permission to submit belongs to a run you start yourself
([[ADR-040-web-console]], [[Permission in context]]).

## Related

- [[Resume requests queue]]
- [[ADR-040-web-console]]
- [[Web console]]
- [[Leases]]
- [[runner]]
- [[core-applications]]
