---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/safety]
source: src/jobhunt/core/context.py, src/jobhunt/apply/submit.py, src/jobhunt/apply/driver.py
milestone: M6b
aliases: [allow_submit, submit permission, LiveNeedsYou]
---
# Permission in context

> **In one sentence:** "this attempt is live" lives in **state** (survives pauses), but "you, now, want it sent" lives in the run's **context** (`allow_submit`), which is never checkpointed — so no later run inherits it.

## Why it matters here
A thread can wait for days. If submit permission were in state, a scheduled run resuming that thread would send it without you. Context not being saved is usually a limitation; here it is the point ([[ADR-030-live-submit-protocol]]).

## How jobhunt uses it
| Fact | Where | Set by |
|---|---|---|
| attempt is live | `state["mode"]` | `jobhunt apply --live` |
| this run may submit | `AppContext.allow_submit` ([[core-context]]) | `approve --submit`, `continue --submit`, console live approval (tick + company name) |

- Gate 3 in `submit` ([[apply-submit]]): without `allow_submit` → `not_submitted`.
- `driver._run(..., allow_submit=)` ([[apply-driver]]); the [[runner]] never sets it.
- A queued live approval raises `LiveNeedsYou` ([[Resume requests queue]]).

## The shape
```python
# Gate 3: your permission for THIS run (only `approve --submit` / `continue --submit`).
if not getattr(ctx, "allow_submit", False):
    return _out("not_submitted", "this run was not started with your submit permission")
```

## Gotchas
- Chapter 13's experiment: put `allow_submit` in state and a later unattended resume would submit without you.

## Learn more
[[Ch13-side-effects]] · [[Ch16-serving-graphs]] · [[Ch01-langgraph-mental-model]]

## Related
[[Runtime context]] · [[Dry run vs live]] · [[At most once]] · [[Safety model]] · [[CLI reference#jobhunt approve]]
