---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/persistence]
source: src/jobhunt/apply/driver.py, src/jobhunt/apply/form_agent.py
milestone: M3
aliases: [durability, durability="sync", durability="exit"]
---
# Durability

> **In one sentence:** `ainvoke(..., durability=...)` chooses when checkpoints hit disk: `"exit"` (only at the end or a pause), `"async"` (in the background, the default) or `"sync"` (before the next step starts).

## Why it matters here
Once a submit step exists, "did we already click?" must never depend on a checkpoint that was still being written. A step that ran must be a step that is saved.

## How jobhunt uses it
- `apply.driver._run` always invokes application threads with `durability="sync"` ([[apply-driver]]).
- `form_agent.read` invokes the nested agent with `durability="exit"` ([[apply-form-agent]]).
- Discover, triage and tracker have no checkpointer, so durability does not apply.
- Crash recovery: `jobhunt continue` calls `ainvoke(None, config)`; only unfinished steps re-run (`test_crash_then_continue_from_the_last_checkpoint`).

## The shape
```python
await graph.ainvoke(inputs, thread_config(app),
                    context=AppContext(services=services, mode=app["mode"], ...),
                    durability="sync")
```

## Gotchas
- A nested graph **inherits** the parent's durability. The form agent (no checkpointer) inside a `"sync"` run crashed with `AttributeError: ... '_put_checkpoint_fut'`; `"exit"` fixes it, and the "durability has no effect" warning is silenced.
- Even `"sync"` is not the record of a side effect: the [[Write-ahead record]] in SQLite is.

## Learn more
[[Ch07-checkpoints-threads]] · [[Ch14-agents]] · [[ADR-030-live-submit-protocol]]

## Related
[[Checkpointer]] · [[At most once]] · [[create_agent]] · [[Command resume]] · [[Threads]]
