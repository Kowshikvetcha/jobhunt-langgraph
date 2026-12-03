---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/persistence]
source: src/jobhunt/apply/driver.py, src/jobhunt/core/applications.py
milestone: M3
aliases: [thread_id, thread_config, job:<id>:<n>, attempt thread]
---
# Threads

> **In one sentence:** a thread is one saved execution history, identified by `configurable.thread_id`; in jobhunt one application attempt is one thread, `job:<job id>:<attempt>`.

## Why it matters here
A finished attempt's history must never change, and one job waiting for you must not block any other — so each attempt gets its own **top-level** thread ([[ADR-018-thread-per-attempt]]).

## How jobhunt uses it
- `ApplicationStore.create` ([[core-applications]]) picks the next attempt number and writes `thread_id = "job:<job id>:<n>"` into [[table-applications]].
- `thread_config(app, checkpoint_id)` in [[apply-driver]] builds the config, adding `metadata` (`graph_version`, `application_id`) that is stored on every checkpoint.
- A finished thread is never resumed (`Finished`); trying again is a new attempt with a new thread.
- Pending work is listed from SQL (the row mirrors the thread), never by opening threads.

## The shape
```python
def thread_config(app, checkpoint_id=None):
    configurable = {"thread_id": app["thread_id"]}
    if checkpoint_id:
        configurable |= {"checkpoint_id": checkpoint_id, "checkpoint_ns": ""}
    return {"configurable": configurable,
            "metadata": {"graph_version": app["graph_version"], "application_id": app["id"]}}
```

## Gotchas
- An interrupt anywhere inside a graph pauses all of it: that is why the daily run is not one big graph ([[ADR-039-daily-runner]]).
- `GRAPH_VERSION` (`application-v7`) in checkpoint metadata tells which graph layout a days-old paused thread was started with.
- Writing to one checkpoint needs `checkpoint_ns` (`""` for the top level).

## Learn more
[[Ch07-checkpoints-threads]] · [[Ch16-serving-graphs]] · [[CLI reference#jobhunt threads]]

## Related
[[Checkpointer]] · [[Leases]] · [[Application stages]] · [[Interrupts]] · [[table-applications]]
