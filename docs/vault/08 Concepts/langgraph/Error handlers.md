---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/reliability]
source: src/jobhunt/discover/nodes.py, src/jobhunt/triage/nodes.py, src/jobhunt/tracker/nodes.py
milestone: M1
aliases: [error_handler, NodeError, fetch_failed, __error_handler__]
---
# Error handlers

> **In one sentence:** `add_node(..., error_handler=fn)` calls `fn(task_input, NodeError)` once a node has failed for good, and the handler's update **replaces** the failed task's, so one failure becomes one record instead of a crashed run.

## Why it matters here
In a fan-out of 114 boards (or 36 LLM calls), one broken item must not fail the super-step for all the others. Handlers turn "failed for good" into data while nodes stay focused on the happy path ([[Errors as data]]).

## How jobhunt uses it
- `fetch_failed` ([[discover-nodes]]) for both `fetch_source` and `scan_site`: an `error` result row, then `goto="collect"`.
- `fetch_jd_failed`, `assess_failed`, `judge_failed` ([[triage-nodes]]): `assess_failed` turns `BudgetExceeded` into `pending / budget_exhausted` so tomorrow's run asks again.
- `classify_failed` ([[tracker-nodes]]): the batch's mail stays `pending`.
- Every handler returns a `Command(update=..., goto=...)`.

## The shape
```python
async def fetch_failed(task: FetchTask, error: NodeError) -> Command:
    exc = error.error
    message = f"{type(exc).__name__}: {exc}"[:500]
    return Command(update={"results": [_result(task, "error", error=message)]},
                   goto="collect")
```

## Gotchas
- The handler runs as a hidden node (`__error_handler__fetch_source`) with **no edges**: without `goto="collect"`, a run where every fetch failed ended silently with no health records (`test_every_source_failing_still_finishes`).
- It is called after retries are used up, or at once for exceptions `retry_on` does not cover.
- A handler that raises fails the run: keep handlers trivial.
- Diagrams show the hidden node; it is not a wiring bug.

## Learn more
[[Ch04-reliability]] · [[ADR-012-fan-out-failures]] · [[Spikes]] · [[Test suite#test_discover_graph.py]]

## Related
[[RetryPolicy]] · [[TimeoutPolicy]] · [[Command resume]] · [[Super-step]] · [[Source health]] · [[LLM budget]]
