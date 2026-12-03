---
type: adr
tags: [jobhunt/adr, jobhunt/foundations]
source: docs/decisions/ADR-001-graph-api.md
milestone: M0
aliases: [ADR-001, "ADR 001", Graph API decision]
---

# ADR-001: Use the LangGraph Graph API

> **Every pipeline is a `StateGraph` (declared state, nodes, edges), not the Functional API; `build()` returns the uncompiled builder so the caller picks how to compile.**

## Status
Accepted · **M0** · 2026-11-29

## Context
- LangGraph offers two front-ends to one runtime: the **Graph API** (`StateGraph`: declare state, nodes and edges, then compile) and the **Functional API** (`@entrypoint` / `@task`: plain Python control flow, tasks checkpointed).
- jobhunt is both a learning project and a long-lived pipeline with pauses, resumes and many branches.

## Decision
- Graph API everywhere.
- Each graph module has a `build()` that returns the **uncompiled** builder: real runs compile it with a checkpointer, Studio and tests compile it without one.

## Alternatives considered
| Option | For | Against |
|---|---|---|
| **Graph API** (chosen) | explicit nodes/edges; drawable with `get_graph().draw_mermaid()`; Studio shows the structure; Send, subgraphs, interrupts and node retry/cache/timeouts are documented against it first | more boilerplate; control flow lives in edges, not Python `if`s |
| Functional API | less code, normal loops and ifs | no static picture; a checkpointed entrypoint takes one JSON-serialisable input; the docs now position it mainly for wrapping other frameworks' agents |

## Consequences / trade-offs
- Each pipeline stage is a diagram you can read before the code (`jobhunt diagrams` writes them to `docs/graphs/`).
- Routing logic sits in small routing functions that are tested on their own.
- Matches the docs' current advice: use the Graph API for new agents and workflows.

## Where in the code
- [[playground-jd-summary]] — the first graph; `build()` and a module-level `graph = build().compile()` for Studio
- [[discover-graph]], [[triage-graph]], [[apply-graph]], [[answers-graph]], [[tailor-graph]], [[tracker-graph]] — every later `build()`
- [[config-langgraph-json]] — which compiled graphs Studio serves
- [[cli]] — `diagrams` draws every graph

## Concepts
- [[StateGraph]] — the builder this ADR commits to
- [[Nodes and edges]] · [[Conditional edges]] — where control flow lives
- [[Agent Server and Studio]] — why a drawable structure matters

## Related ADRs
- [[ADR-002-hybrid-workflow]] — what kind of logic runs inside those graphs
- [[ADR-005-async-first]] — how the nodes are written

## Related
- [[Decisions MOC]]
- [[Ch01-langgraph-mental-model]]
- [[Graphs MOC]]
- [[JD summary (graph)]]
- [[lib-langgraph]]
