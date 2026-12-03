---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/persistence]
source: src/jobhunt/apply/driver.py
milestone: M3
aliases: [AsyncSqliteSaver, checkpoint, StateSnapshot, aget_state, persistence]
---
# Checkpointer

> **In one sentence:** a checkpointer saves the graph's state after every super-step, per thread, so a run can pause, crash, and continue later from another process.

## Why it matters here
An application waits for you for hours or days, across program exits and reboots. Only the application graph needs that; discover, triage and tracker restart cheaply and run without one.

## How jobhunt uses it
- `apply.driver.open_graph` compiles the application graph with `AsyncSqliteSaver.from_conn_string(state/checkpoints.db)` and the [[Store]] ([[apply-driver]], [[Checkpoints database]]).
- `_sync_row` reads `graph.aget_state(config)` after each run and mirrors "waiting for what" into the applications row ([[Application stages]]).
- `prune` deletes old threads with `checkpointer.adelete_thread`; `history` lists checkpoints ([[Time travel]]).
- Subgraphs (answers, tailor) have no checkpointer of their own: they are saved in the parent's thread. The form agent uses `checkpointer=False`.

## The shape
```python
async with (AsyncSqliteSaver.from_conn_string(str(paths.checkpoints_db)) as saver,
            open_store(services) as store):
    graph = build().compile(checkpointer=saver, store=store, name="application")
    snap = await graph.aget_state(thread_config(app))   # values, next, interrupts, metadata
```

## Gotchas
- Checkpoints are execution state, not your record: `jobhunt prune-threads` deletes them and the `applications` rows stay.
- Studio's `langgraph dev` supplies its own persistence, so exported graphs compile without one.
- `InMemorySaver` is the same idea for tests (`test_spike_agent_in_node.py`).

## Learn more
[[Ch07-checkpoints-threads]] · [[ADR-018-thread-per-attempt]] · [[ADR-009-sqlite]] · [[Test suite#test_application.py]]

## Related
[[Threads]] · [[Durability]] · [[Interrupts]] · [[Time travel]] · [[lib-langgraph-checkpoint-sqlite]] · [[Application (graph)]]
