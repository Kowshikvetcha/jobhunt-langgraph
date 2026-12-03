---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/reliability]
source: src/jobhunt/core/jobs.py, src/jobhunt/discover/nodes.py
milestone: M1
aliases: [failure streak, fail_streak, source_runs, record_round, health is data]
---
# Source health

> **In one sentence:** every source's outcome in every run is a row (`ok`, `empty`, `not_found`, `error`), and each board keeps its last status and a failure streak — so "failed" and "empty" are different facts.

## Why it matters here
The old system returned `[]` on any failure: a flaky API silently dropped a day's jobs and a moved board stayed "empty" forever.

## How jobhunt uses it
- `fetch_source` / `fetch_failed` return a `SourceResult` per source ([[discover-nodes]], [[Error handlers]]); `collect` passes them to `JobsRepo.record_round` ([[core-jobs]]).
- [[table-source_runs]]: one row per source per run — status, counts, error text, duration; [[table-discover_runs]] holds the run.
- [[table-boards]]: `last_status`, `fail_streak` (reset by `HEALTHY = ("ok", "empty")`), `last_checked`; discovered boards retire after 3 × not found ([[Board registry]]).
- `jobhunt boards` shows every board, its last result and streak ([[CLI reference#jobhunt boards]]).

## The shape
```sql
fail_streak = CASE WHEN ? IN ('ok', 'empty') THEN 0 ELSE fail_streak + 1 END
```

## Gotchas
- A curated board that keeps failing is shown to you, never removed automatically.
- When every source failed, the run once ended with no health rows at all — fixed by `goto="collect"`.

## Learn more
[[Ch04-reliability]] · [[ADR-012-fan-out-failures]] · [[ADR-013-board-registry]]

## Related
[[Errors as data]] · [[Board registry]] · [[RetryPolicy]] · [[Discover (graph)]] · [[table-source_runs]]
