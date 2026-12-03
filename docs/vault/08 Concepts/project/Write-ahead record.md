---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/core/attempts.py, src/jobhunt/apply/submit.py
milestone: M6b
aliases: [write-ahead, mark_clicked, submit_clicked, record before acting]
---
# Write-ahead record

> **In one sentence:** durably write what you are about to do *before* doing it, so a crash in between leaves evidence — jobhunt's `submit_clicked` row.

## Why it matters here
The other order (click, then record) has a window where an application went out and nothing remembers it.

## How jobhunt uses it
- `AttemptStore.mark_clicked(attempt_id)` in [[core-attempts]]: `started → submit_clicked`, on a connection with SQLite's default `synchronous=FULL` (survives a power cut) ([[table-attempts]]).
- Called in `_fill_and_click` (portal forms) and `_apply_on_naukri` in [[apply-submit]], immediately before the click.
- Every crash point lands somewhere safe:

| Dies... | Row says | Next run |
|---|---|---|
| after claim, before click | `started` | closed `not_sent`, may retry |
| between mark and click | `submit_clicked` | you are asked |
| after the click | `submit_clicked` | you are asked |

## The shape
```python
await asyncio.to_thread(attempts.mark_clicked, aid)   # durable first
await button.click()                                    # then the side effect
```

## Gotchas
- Discover's job data uses `synchronous=NORMAL` (fetchable again); submit records keep `FULL` ([[ADR-011-postings-out-of-state]]).
- Two SQLite connections writing inside one open transaction gave "database is locked": commit per statement.

## Learn more
[[Ch13-side-effects]] · [[ADR-030-live-submit-protocol]] · [[Test suite#test_attempts.py]]

## Related
[[At most once]] · [[Attempt lifecycle]] · [[Partial unique index]] · [[Durability]] · [[Domain database]]
