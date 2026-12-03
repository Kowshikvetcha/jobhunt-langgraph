---
type: table
tags: [jobhunt/table, jobhunt/apply]
source: src/jobhunt/core/db.py
milestone: M6
aliases: [attempts, submit attempts]
---

# table-attempts

> **One row per live submit attempt. The click is recorded before it happens; after it, an attempt is never "failed" — only confirmed or unconfirmed until you say.**

Added by migration **5** (M6b) in [[Schema migrations]]. Lives in the [[Domain database]]. Its connection keeps `synchronous=FULL`.

## Columns

| Column | Type | Meaning |
|---|---|---|
| `id` | INTEGER PK | attempt id |
| `application_id` | INTEGER NOT NULL, FK → [[table-applications]] | the thread |
| `job_id` | TEXT NOT NULL, FK → jobs | the job |
| `status` | TEXT, CHECK `started` / `not_sent` / `submit_clicked` / `submit_unconfirmed` / `confirmed` | [[Attempt lifecycle]] |
| `packet_hash` | TEXT NOT NULL | hash of the exact packet you approved ([[Approval packet hash]]) |
| `resume_sha` | TEXT | sha256 of the résumé file sent |
| `started_at`, `clicked_at`, `finished_at` | TEXT | lifecycle timestamps |
| `confirmation_url`, `confirmation_text` | TEXT | the site's "thank you" evidence |
| `otp` | TEXT | security code entered, if any |
| `detail` | TEXT | why not sent / unconfirmed, your note |

## Indexes

- **`attempts_one_blocking`** — `UNIQUE (job_id) WHERE status IN ('started','submit_clicked','submit_unconfirmed','confirmed')`: SQLite itself refuses a second blocking attempt for a job. `not_sent` does not block, so a refused try can be retried ([[Partial unique index]], [[At most once]]).
- `attempts_application` on `(application_id)`.

## Lifecycle (from `core/attempts.py`)

`claim()` → started · `mark_clicked()` → submit_clicked (**written before the click**) · `finish()` → confirmed / submit_unconfirmed / not_sent · `resolve()` → your answer · `withdrawn()` → not_sent (Naukri only, needs the page's own evidence) · `expire_stale()` closes `started` rows older than `[submit] stale_started_minutes` as not_sent.

## Who reads / writes

- **Writes:** [[core-attempts]], called from [[apply-submit]] (claim, mark_clicked, finish, withdrawn, expire_stale) and [[apply-nodes]] (`record_manual` when you applied by hand, and `resolve` when the thread is resumed with your "did it go through?" answer from `jobhunt sent` or the console).
- **Reads:** `open_blockers` (submitting stops above `[submit] max_open_blockers`), `already_applied` (same company + title), `latest_for_application`, `listing` (`jobhunt attempts`); [[core-applications]] and [[core-mail-store]] join it.

## Related

- [[Write-ahead record]]
- [[ADR-030-live-submit-protocol]]
- [[core-attempts]]
- [[apply-submit]]
- [[table-otp_codes]]
- [[Fail closed]]
- [[Test suite#test_attempts.py]]
