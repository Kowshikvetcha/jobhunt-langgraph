---
type: library
tags: [jobhunt/library, jobhunt/langgraph]
source: pyproject.toml, uv.lock
milestone: M0
aliases: [langgraph, LangGraph]
---

# lib-langgraph

> **The runtime every jobhunt stage is built on: typed state, nodes and edges, `Send` fan-out, retry/timeout/cache policies, checkpoints, interrupts and streaming.**

## Version
- `langgraph>=1.2,<1.3` (runtime); locked **1.2.24**. Pulls `langgraph-checkpoint` 4.3.2 (saver base classes, serialisation) and `langchain-core`.
- Kept on the 1.2 line: per-node timeouts (async nodes only), `TimeoutPolicy` with idle timeouts and `interrupt(..., response_schema=...)` are used throughout.

## Why it was chosen
- [[ADR-001-graph-api]]: the Graph API everywhere; `build()` returns an uncompiled builder so callers choose checkpointer/cache.
- [[ADR-005-async-first]]: async nodes (timeouts work only there). [[ADR-012-fan-out-failures]]: `Send` + `RetryPolicy` + `error_handler`.
- [[ADR-015-llm-cache]]: `CachePolicy` + `SqliteCache`. [[ADR-018-thread-per-attempt]]: one thread per attempt, `durability="sync"`. [[ADR-026-subgraph-called-from-node]].

## Where it is used
| What | Modules |
|---|---|
| Graph builders | [[discover-graph]], [[triage-graph]], [[tracker-graph]], [[apply-graph]], [[answers-graph]], [[tailor-graph]], [[playground-jd-summary]], [[playground-loop-probe]] |
| Nodes (`Runtime`, `Send`, `Command`, `interrupt`) | [[discover-nodes]], [[triage-nodes]], [[tracker-nodes]], [[apply-nodes]], [[apply-submit]], [[answers-nodes]], [[tailor-nodes]] |
| Run, resume, stream | [[apply-driver]], [[cli]], [[runner]], [[web-app]] |
| Context and Store types | [[core-context]] (`Runtime[AppContext]`), [[answers-bank]] (`BaseStore`) |

## Key APIs used here
- `StateGraph(State, context_schema=AppContext, input_schema=..., output_schema=...)`, `add_node(..., retry_policy=, timeout=, error_handler=, cache_policy=)`, `add_conditional_edges`, `compile(checkpointer=, store=, cache=, name=)`.
- `langgraph.types`: `Send`, `Command(update=, goto=)` (error handlers) and `Command(resume=...)`, `interrupt(..., response_schema=Decision)`, `RetryPolicy(retry_on=...)`, `TimeoutPolicy(run_timeout=, idle_timeout=, refresh_on="heartbeat")`, `CachePolicy(key_func=, ttl=)`.
- `langgraph.errors.NodeError` / `NodeTimeoutError`; `langgraph.cache.sqlite.SqliteCache` ([[LLM cache database]]).
- `runtime.context`, `runtime.store`, `runtime.stream_writer(...)`, `runtime.heartbeat()`; `astream(stream_mode=["updates", "custom"])`; `aget_state`, `aget_state_history`, `aupdate_state`, `checkpointer.adelete_thread`; `get_graph().draw_mermaid()`.

## Gotchas
- `get_graph()` calls cache key functions with placeholder input: key funcs must use `.get()` (Ch06).
- `SqliteCache` has no `close()`; on Windows its file stays locked until garbage-collected.
- A nested graph inherits the parent's `durability`; the form agent is invoked with `durability="exit"` ([[Ch14-agents]]).
- Writing a fork of one checkpoint needs `checkpoint_ns: ""` ([[Ch07-checkpoints-threads]]).
- Behaviour was pinned down by spikes first: see [[Spikes]].

## Tests
[[Test suite#test_discover_graph.py]], [[Test suite#test_triage_graph.py]], [[Test suite#test_application.py]], [[Test suite#test_spike_agent_in_node.py]].

## Related
- [[StateGraph]]
- [[Send fan-out]]
- [[RetryPolicy]]
- [[CachePolicy]]
- [[Interrupts]]
- [[lib-langgraph-checkpoint-sqlite]]
- [[lib-langchain]]
- [[Ch01-langgraph-mental-model]]
- [[Graphs MOC]]
