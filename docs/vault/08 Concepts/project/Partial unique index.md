---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/storage]
source: src/jobhunt/core/db.py, src/jobhunt/core/attempts.py, src/jobhunt/core/applications.py
milestone: M3
aliases: [attempts_one_blocking, applications_one_open, unique WHERE, database-enforced invariant]
---
# Partial unique index

> **In one sentence:** a SQLite unique index with a `WHERE` clause is unique only among rows that match it — so "one blocking attempt per job" is enforced by the database, not by an `if`.

## Why it matters here
Two processes (daily run, CLI, console) can race to claim the same job. An `if` checked in Python loses that race; the index makes SQLite reject the second insert.

## How jobhunt uses it
- `attempts_one_blocking` (migration 5, [[table-attempts]]): unique `job_id` among `started`, `submit_clicked`, `submit_unconfirmed`, `confirmed`. `AttemptStore.claim` turns the `IntegrityError` into `AttemptBlocked` ([[core-attempts]]).
- `applications_one_open` (migration 4, [[table-applications]]): one `running`/`waiting` application per job; `ApplicationStore.create` raises `AlreadyOpen` ([[core-applications]]).
- `not_sent` is outside the index (a refused try may be retried); `confirmed` is inside (never applied to twice). The same posting under another id is caught separately by `already_applied` (company + title).

## The shape
```sql
CREATE UNIQUE INDEX attempts_one_blocking ON attempts(job_id)
    WHERE status IN ('started', 'submit_clicked', 'submit_unconfirmed', 'confirmed');
CREATE UNIQUE INDEX applications_one_open ON applications(job_id)
    WHERE stage IN ('running', 'waiting');
```

## Gotchas
- Chapter 13's experiment: drop `'confirmed'` from the index and a test fails — the mistake it prevents is applying twice to a job already sent.

## Learn more
[[Ch13-side-effects]] · [[Ch07-checkpoints-threads]] · [[Schema migrations]]

## Related
[[At most once]] · [[Attempt lifecycle]] · [[Application stages]] · [[lib-sqlite]] · [[Domain database]]
