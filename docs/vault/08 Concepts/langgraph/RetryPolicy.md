---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/reliability]
source: src/jobhunt/discover/graph.py, src/jobhunt/triage/graph.py, src/jobhunt/tracker/graph.py
milestone: M1
aliases: [retry_policy, FETCH_RETRY, LLM_RETRY, backoff]
---
# RetryPolicy

> **In one sentence:** `add_node(..., retry_policy=RetryPolicy(...))` re-runs a failed node attempt after a growing pause, but only for exceptions listed in `retry_on`.

## Why it matters here
Retry what can succeed later (a 429, a hang), never what cannot (a 403, a parsing bug), and keep that rule in one visible place: the graph, not the HTTP client ([[ADR-010-http-client]]).

## How jobhunt uses it
- `FETCH_RETRY` in [[discover-graph]]: 3 attempts, 2 s then 6 s, `retry_on=(TransientHTTPError, NodeTimeoutError)`; `HTTP_RETRY` in [[triage-graph]] is the same for `fetch_jd`.
- `LLM_RETRY` (triage `assess_fit`/`judge`, tracker `classify`): 2 attempts, `retry_on=(NodeTimeoutError,)` only — the provider SDK already retries 429/5xx (`max_retries` in [[config-models]]), so retrying them again would multiply attempts.
- `SITE_RETRY = RetryPolicy(max_attempts=1)` for `scan_site`: a login page or bot check will not go away by asking again.
- `TransientHTTPError` (which failures count as transient) lives in [[core-http]]; `BudgetExceeded` is deliberately **not** retried.

## The shape
```python
FETCH_RETRY = RetryPolicy(
    max_attempts=3, initial_interval=2.0, backoff_factor=3.0,
    retry_on=(TransientHTTPError, NodeTimeoutError),
)
builder.add_node("fetch_source", fetch_source, retry_policy=FETCH_RETRY,
                 timeout=FETCH_TIMEOUT, error_handler=fetch_failed)
```

## Gotchas
- An explicit `retry_on` **replaces** the default rule: timeouts stopped being retried until `NodeTimeoutError` was listed (`send_retry_error_handler.py` in [[Spikes]]).
- A retry re-runs the whole node: writes inside it must be idempotent (`upsert_postings` uses `ON CONFLICT ... DO UPDATE`).
- Pick one retry layer per failure kind: SDK for LLM rate limits, graph for HTTP and hangs.

## Learn more
[[Ch04-reliability]] · [[Ch06-models-judges-cost]] · [[ADR-012-fan-out-failures]] · [[Test suite#test_discover_graph.py]]

## Related
[[TimeoutPolicy]] · [[Error handlers]] · [[Errors as data]] · [[Source health]] · [[core-http]]
