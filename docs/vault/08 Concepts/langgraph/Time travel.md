---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/persistence]
source: src/jobhunt/apply/driver.py, scripts/spikes/interrupt_resume.py
milestone: M3
aliases: [aget_state_history, aupdate_state, replay, fork, history]
---
# Time travel

> **In one sentence:** a thread's past checkpoints can be listed (`aget_state_history`), inspected (`aget_state` with a `checkpoint_id`), **replayed** (invoke from one) or **forked** (`aupdate_state` writes a new branch).

## Why it matters here
It is the debugger for paused applications: what did the thread know at each step, what was it waiting for? But replay and fork re-run nodes — and one of those nodes submits — so jobhunt only **reads** history.

## How jobhunt uses it
- `driver.history` iterates `aget_state_history` (newest first): checkpoint id, step, `next`, waiting kind, `graph_version` ([[apply-driver]]).
- `driver.state_at` reads one checkpoint's values — `jobhunt history <#> --at <id>` ([[CLI reference#jobhunt history]]).
- Fork via `aupdate_state` appears only in tests (`test_history_and_a_fork_rerun_side_effects`) and the `interrupt_resume.py` spike.

## The shape
```python
async for snap in graph.aget_state_history(thread_config(app)):
    snap.config["configurable"]["checkpoint_id"], snap.next, snap.interrupts
values = (await graph.aget_state(thread_config(app, checkpoint_id))).values
```

## Gotchas
- Replaying the "waiting for approval" checkpoint with *reject* still produced *approve*: the pending resume value is saved with it. Answer differently only by forking.
- A fork re-ran `record` and rewrote the domain row: keep side effects in idempotent nodes and history read-only.
- Writing a fork needs `checkpoint_ns` (`""`), else `KeyError('checkpoint_ns')`.

## Learn more
[[Ch07-checkpoints-threads]] · [[Spikes]] · [[Test suite#test_application.py]]

## Related
[[Checkpointer]] · [[Threads]] · [[Command resume]] · [[At most once]] · [[Runbook - Studio and debugging]]
