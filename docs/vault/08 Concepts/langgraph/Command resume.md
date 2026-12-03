---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/hitl]
source: src/jobhunt/apply/driver.py, src/jobhunt/web/app.py
milestone: M3
aliases: [Command, Command(resume=), resume with None, goto, Command(update=)]
---
# Command resume

> **In one sentence:** `graph.ainvoke(Command(resume=value), config)` answers a thread's pending interrupt; `ainvoke(None, config)` carries on from the last checkpoint with no new input; and `Command(update=..., goto=...)` lets a node or handler both update state and choose the next node.

## Why it matters here
Every CLI command and every console button is a separate process or request. The only thing connecting "pause" and "answer" is the thread id and the checkpointer — nothing is in memory in between.

## How jobhunt uses it
- [[apply-driver]]: `decide` (approve/reject; reject at the questions sends `{"answers": {}, "abandon": True}`), `answer_questions`, `answer_sent`, `answer_handoff` — each resumes via `_run`, which takes the [[Leases|lease]] first.
- `continue_` resumes with `None` after a crash ([[CLI reference#jobhunt continue]]).
- The console schedules the same driver calls as background tasks (`resume_later` in [[web-app]]).
- `Command(update=..., goto=...)` is returned by every error handler (`fetch_failed`, `assess_failed`, `classify_failed`) and by triage nodes ([[Error handlers]]).

## The shape
```python
# answer the pending interrupt() of this thread, from any process
await _run(services, graph, app, Command(resume={"answers": answers}), http)
# crash recovery: no new input, carry on
await graph.ainvoke(None, thread_config(app), context=..., durability="sync")
```

## Gotchas
- A pause inside a subgraph is resumed through the **parent's** thread; finished subgraph tasks and the parallel branch are not re-run.
- A finished thread cannot be resumed (`Finished`); a thread not waiting raises `NotWaiting`.
- Replaying an old checkpoint replays the recorded answer too ([[Time travel]]).

## Learn more
[[Ch08-interrupts]] · [[Ch16-serving-graphs]] · [[Spikes]]

## Related
[[Interrupts]] · [[Checkpointer]] · [[Resume requests queue]] · [[Web console]] · [[Runbook - review and approve]]
