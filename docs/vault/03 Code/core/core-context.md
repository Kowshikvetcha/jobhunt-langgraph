---
type: module
tags: [jobhunt/module, jobhunt/core, jobhunt/langgraph]
source: src/jobhunt/core/context.py
milestone: M0
aliases: [core/context.py, jobhunt.core.context, AppContext, get_services, get_http]
---

# core/context.py

> **`AppContext`, the runtime context every jobhunt graph declares as its `context_schema`, and the two helpers nodes use to get their dependencies from it.**

## Purpose

LangGraph separates what a graph works on (**state**, checkpointed) from per-run dependencies (**context**, not checkpointed). `AppContext` is that context: the run mode, whether this run may submit, the `Services` bundle and the run's HTTP client. Nodes declare `runtime: Runtime[AppContext]` and call `get_services(runtime)` / `get_http(runtime)`, so a node never imports a model or a database ([[Dependency injection]]).

## Where it sits

- **Declared by:** every graph (`StateGraph(State, context_schema=AppContext)`): [[discover-graph]], [[triage-graph]], [[apply-graph]], [[answers-graph]], [[tailor-graph]], [[tracker-graph]], [[playground-jd-summary]].
- **Built by callers:** [[cli]] (`context=AppContext(services=..., http=...)`), [[runner]], [[web-app]], the [[apply-driver]] (which also sets `mode` and `allow_submit`).
- **Calls:** [[core-services]] (`adefault_services`), [[core-http]] (`HttpClient.from_settings`).

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `AppContext` | dataclass | `mode` (`dry_run` default, or `live`), `allow_submit` (False), `services` (Any), `http` (Any) |
| `get_services(runtime)` | async function | `runtime.context.services` if given, else the config-built defaults (CLI fallback, Studio) |
| `_studio_http` | module global | one shared `HttpClient` for Studio runs |
| `get_http(runtime)` | async function | `runtime.context.http` if given, else the shared Studio client (built in a worker thread) |

## How it works

```mermaid
flowchart LR
    C["caller<br/>cli · runner · web · driver"] -- "context=AppContext(...)" --> G["graph.ainvoke / astream"]
    G --> N["node(state, runtime)"]
    N -- "get_services(runtime)" --> S["Services"]
    N -- "get_http(runtime)" --> H["HttpClient"]
    ST["Studio / langgraph dev<br/>(no context)"] -.-> G
    S -. "fallback" .-> D["adefault_services()"]
```

Tests pass fake models and a fake network through the very same fields, which is why no node needs a test-only code path.

## Design decisions

- [[ADR-003-model-roles]] — models reach nodes through the context, not `configurable`.
- [[ADR-030-live-submit-protocol]] — `allow_submit` is set only by a run you start (`approve --submit`, `continue --submit`); the daily runner never sets it.
- [[ADR-005-async-first]] — fallbacks are built off the event loop.

## Concepts used

[[Runtime context]] · [[Dependency injection]] · [[Permission in context]] · [[Dry run vs live]] · [[Agent Server and Studio]]

## Libraries

[[lib-langgraph]] (`langgraph.runtime.Runtime`) · [[lib-python-stdlib]] (`dataclasses`)

## Config and data

None directly; the fallback services read [[config-settings]] and [[data-preferences]].

## Tests

Every graph test builds an `AppContext` with fakes: [[Test suite#test_jd_summary.py]], [[Test suite#test_discover_graph.py]], [[Test suite#test_triage_graph.py]], [[Test suite#test_application.py]], [[Test suite#test_submit_flow.py]], [[Test suite#test_tracker.py]].

## Gotchas

- **Context is not saved in checkpoints** (LEARN): anything that must survive a pause and resume goes in **state**. Whether a thread *may* submit is re-decided on every resume from the context, so permission cannot leak from one run into a later one.
- `services` and `http` are typed `Any` so Studio can render the context schema.
- Studio passes no context: `get_http` keeps one client for the life of the `langgraph dev` process.

## Related

- [[core-services]]
- [[Runtime context]]
- [[Dependency injection]]
- [[Permission in context]]
- [[apply-driver]]
- [[Code walkthrough summary]]
- [[pkg-core]]
