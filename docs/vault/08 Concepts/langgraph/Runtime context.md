---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/core/context.py, src/jobhunt/core/services.py, src/jobhunt/apply/driver.py
milestone: M0
aliases: [context_schema, AppContext, Runtime, runtime.context, get_services]
---
# Runtime context

> **In one sentence:** `StateGraph(State, context_schema=AppContext)` lets a node take `runtime: Runtime[AppContext]` and read per-run dependencies from `runtime.context`, which is passed to `invoke(..., context=...)` and is **never checkpointed**.

## Why it matters here
It is how models, budget, HTTP client and browser reach nodes without living in state, and how tests swap them for fakes ([[Dependency injection]]). Not being checkpointed is used deliberately for submit permission.

## How jobhunt uses it
- `AppContext` in [[core-context]]: `mode` (`dry_run`/`live`), `allow_submit`, `services` (a `Services` bundle, [[core-services]]), `http` (the run's `HttpClient`).
- Nodes call `get_services(runtime)` / `get_http(runtime)`, which fall back to config-built defaults when no context is given (CLI one-shots, Studio).
- `apply.driver._run` passes `AppContext(services, mode, http, allow_submit)` on every run ([[apply-driver]]).
- The same `runtime` also carries `runtime.store` ([[Store]]), `runtime.stream_writer` ([[Custom stream]]) and `runtime.heartbeat()` ([[Idle timeout and heartbeat]]).
- The form agent has its own context class, `FormAgentContext`, reached through `ToolRuntime` ([[Tools and ToolRuntime]]).

## The shape
| | State | Context | Config |
|---|---|---|---|
| example | `job`, `packet_hash`, `mode` | `AppContext(services, allow_submit)` | `thread_id`, `max_concurrency` |
| checkpointed? | yes | **no** | thread id only |

## Gotchas
- Because context is not saved, whether a thread *may ever* submit is `state["mode"]`; whether *this run* may is `context.allow_submit` ([[Permission in context]]).
- `services` and `http` are typed `Any` so Studio can render the context schema.
- Studio runs pass no context, so they share one HTTP client for the life of `langgraph dev`.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch13-side-effects]] · [[ADR-030-live-submit-protocol]]

## Related
[[Dependency injection]] · [[Permission in context]] · [[Dry run vs live]] · [[StateGraph]] · [[core-context]]
