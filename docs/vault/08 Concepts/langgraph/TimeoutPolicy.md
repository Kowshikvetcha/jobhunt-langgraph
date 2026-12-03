---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/reliability]
source: src/jobhunt/discover/graph.py, src/jobhunt/triage/graph.py, src/jobhunt/tracker/graph.py
milestone: M1
aliases: [timeout, run_timeout, NodeTimeoutError, FETCH_TIMEOUT, LLM_TIMEOUT]
---
# TimeoutPolicy

> **In one sentence:** `add_node(..., timeout=TimeoutPolicy(run_timeout=...))` (or a plain number) caps one node **attempt**; when it fires, the coroutine is cancelled and `NodeTimeoutError` is raised.

## Why it matters here
A request that never ends would otherwise hold a fan-out slot (or the whole run) forever. A timed-out attempt then flows into the same retry and error-handler path as any other failure.

## How jobhunt uses it
- `FETCH_TIMEOUT = TimeoutPolicy(run_timeout=180)` for `fetch_source` ([[discover-graph]]); each HTTP request also has its own 30 s timeout.
- `fetch_jd` gets `timeout=120` (a float) in [[triage-graph]].
- `LLM_TIMEOUT = TimeoutPolicy(run_timeout=300)` for triage's `assess_fit`/`judge` and tracker's `classify` — it includes waiting for the rate limiter.
- `site_timeout(cfg)` gives the Naukri scan a 40-minute hard cap plus an idle clock ([[Idle timeout and heartbeat]]).
- The [[runner]] caps a whole **step** separately with `asyncio.wait_for(step, step_minutes)` — a TimeoutPolicy never covers a whole run.

## The shape
```python
FETCH_TIMEOUT = TimeoutPolicy(run_timeout=180)
builder.add_node("fetch_source", fetch_source,
                 retry_policy=FETCH_RETRY, timeout=FETCH_TIMEOUT, error_handler=fetch_failed)
builder.add_node("fetch_jd", fetch_jd, retry_policy=http_retry, timeout=120,
                 error_handler=fetch_jd_failed)
```

## Gotchas
- Cancellation is cooperative: blocking code (`time.sleep`, a CPU loop) cannot be cancelled until it yields — one more reason for `asyncio.to_thread` ([[ADR-005-async-first]]).
- The cap includes time waiting in a host's politeness queue; 30 tasks behind one host's 0.5 s gap wait ~15 s before their first byte.
- Retrying timeouts requires `NodeTimeoutError` in `retry_on` ([[RetryPolicy]]).

## Learn more
[[Ch04-reliability]] · [[Ch16-serving-graphs]] · [[Test suite#test_discover_graph.py]]

## Related
[[RetryPolicy]] · [[Error handlers]] · [[Idle timeout and heartbeat]] · [[Daily run]] · [[max_concurrency]]
