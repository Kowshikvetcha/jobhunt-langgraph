# ADR-001: Use the LangGraph Graph API

- **Status:** accepted
- **Date:** 2026-11-29
- **Milestone:** M0

## Context
LangGraph offers two ways to write the same runtime: the **Graph API**
(`StateGraph`: declare state, nodes and edges, then compile) and the
**Functional API** (`@entrypoint` / `@task`: ordinary Python control flow, with
tasks checkpointed). This project is a learning project and a long-lived
pipeline with pauses, resumes and many branches.

## Options considered
1. **Graph API** — explicit nodes/edges; drawable (`get_graph().draw_mermaid()`);
   Studio shows the structure; every LangGraph feature (Send, subgraphs,
   interrupts, node retry/cache/timeouts) is documented against it first.
   Costs: more boilerplate; control flow lives in edges, not in Python `if`s.
2. **Functional API** — less code, normal loops and ifs. Costs: no static
   visualization; the entrypoint takes a single JSON-serializable input when
   checkpointed; the docs now position it mainly for wrapping agents from other
   frameworks.

## Decision
Graph API everywhere. Uncompiled builders are returned by `build()` functions so
callers choose how to compile (with a checkpointer for real runs, without for
Studio/tests).

## Consequences
- Each pipeline stage is a diagram you can read before the code.
- Routing logic is in small, separately testable functions.
- The docs' current guidance matches: *"use the Graph API for new LangGraph agents and workflows."*

## Links
- https://docs.langchain.com/oss/python/langgraph/graph-api
- https://docs.langchain.com/oss/python/langgraph/functional-api
- `src/jobhunt/playground/jd_summary.py`
