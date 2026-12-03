---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/apply]
source: src/jobhunt/core/applications.py, src/jobhunt/core/db.py, src/jobhunt/apply/driver.py, src/jobhunt/web/view.py
milestone: M3
aliases: [stage, waiting_kind, outcome, OPEN_STAGES, TERMINAL_STAGES, bucket]
---
# Application stages

> **In one sentence:** each attempt's row in `applications` mirrors its thread — `stage` (`running`, `waiting`, `done`, `rejected`, `failed`), what it waits for (`waiting_kind`), and how it ended (`outcome`) — so "what needs me?" is one SQL query.

## Why it matters here
Opening every thread to ask "are you waiting?" does not scale to a console listing hundreds; mirroring the position after each run does ([[ADR-019-applications-table-leases]]).

## How jobhunt uses it
- `_sync_row` in [[apply-driver]] after every run: an interrupt → `waiting` + `waiting_kind` (`review`, `questions`, `approve`, `handoff`, `check_sent`); next nodes → `running`; ended → `record` already wrote stage and outcome.
- `record` in [[apply-nodes]]: outcomes like `approved_dry_run`, `submitted`, `applied_by_you`, `rejected_at_<step>`, `rejected_at_questions`, `skipped_by_you`, `posting_closed`; a rejection → stage `rejected`, else `done`.
- [[core-applications]]: `OPEN_STAGES`, `TERMINAL_STAGES`, `waiting_counts`, `stuck` (running with `last_error`), `listing`, `overview`.
- The console's `bucket(stage, outcome)` ([[web-view]]): sent, waiting, running, dry run, declined, other.

## The shape
```sql
stage TEXT NOT NULL CHECK (stage IN ('running', 'waiting', 'done', 'rejected', 'failed')),
waiting_kind TEXT, waiting_since TEXT, outcome TEXT, last_error TEXT,
```

## Gotchas
- `failed` is allowed by the schema but no code writes it: a run that raised stays `running` with `last_error`, which `stuck()` and `jobhunt continue` pick up.
- `applications_one_open` allows one open attempt per job ([[Partial unique index]]).

## Learn more
[[Ch07-checkpoints-threads]] · [[Ch08-interrupts]] · [[Ch16-serving-graphs]] · [[CLI reference#jobhunt pending]]

## Related
[[Threads]] · [[Leases]] · [[Attempt lifecycle]] · [[Job progress stages]] · [[table-applications]]
