---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/core/attempts.py
milestone: M6b
aliases: [attempt, AttemptStore, started, submit_clicked, submit_unconfirmed, confirmed, not_sent, withdrawn]
---
# Attempt lifecycle

> **In one sentence:** each live submit try is one row in `attempts` that moves through guarded states — `started → submit_clicked → confirmed | submit_unconfirmed`, or `→ not_sent` — and every transition is a conditional SQL `UPDATE`.

## Why it matters here
The row, not the graph, is the truth about what was sent. Guarded transitions make illegal moves (e.g. "not sent" after a click) impossible from code.

## How jobhunt uses it
```mermaid
stateDiagram-v2
    [*] --> started: claim
    started --> not_sent: refused / stale
    started --> submit_clicked: mark_clicked (before the click)
    submit_clicked --> confirmed: "thank you" or receipt mail
    submit_clicked --> submit_unconfirmed: no confirmation / any error
    submit_unconfirmed --> confirmed: you (resolve)
    submit_unconfirmed --> not_sent: you (resolve)
    submit_clicked --> not_sent: withdrawn (Naukri, page evidence)
```
- [[core-attempts]] `AttemptStore`: `claim`, `mark_clicked`, `finish`, `resolve` (only from `HUMAN_ONLY`), `withdrawn`, `expire_stale` (`stale_started_minutes`, 30), `record_manual` (you applied by hand → `confirmed`, [[Hand-off]]), `open_blockers`, `already_applied`.
- `jobhunt attempts` lists them; `jobhunt sent <#> confirmed|not_sent` answers "did it go through?" ([[CLI reference#jobhunt sent]]).

## Gotchas
- A clicked attempt is never "failed": after the click every error means "unconfirmed".
- `withdrawn()` is the one automatic "not sent" after a click, and only with the job page offering **Apply** again ([[ADR-036-naukri-apply-after-approval]]).
- More than `max_open_blockers` (2) unresolved attempts blocks new submits.

## Learn more
[[Ch13-side-effects]] · [[ADR-030-live-submit-protocol]] · [[Test suite#test_attempts.py]]

## Related
[[At most once]] · [[Write-ahead record]] · [[Partial unique index]] · [[table-attempts]] · [[Application stages]]
