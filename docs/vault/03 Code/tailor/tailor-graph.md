---
type: module
tags: [jobhunt/module, jobhunt/tailor, jobhunt/graph]
source: src/jobhunt/tailor/graph.py
milestone: M5
aliases: [tailor/graph.py, jobhunt.tailor.graph, tailor subgraph wiring]
---

# tailor-graph

> **Wiring of the tailor subgraph: an evaluator-optimizer loop that writes a résumé for one job and checks every claim against your master résumé.**

## Purpose

`rewrite` (role `smart`) writes a draft whose bullets cite the master bullets they state; `check` grades it (rules in code first, the judge only if they pass) and sends findings back until the draft passes or `tailor.max_rounds` is spent; `compose` reverts whatever still fails to your own wording; `render` writes Markdown, HTML, a diff and the PDF. Overview: [[Tailor (subgraph)]].

## Where it sits

- **Called from** the application's `tailor` node ([[apply-nodes]]) with explicit state mapping, not added as a node (compare [[answers-graph]]). It never pauses, so it needs no checkpointer of its own: inside a checkpointed node it is saved in the parent's thread.
- The same compiled `graph` serves `jobhunt tailor <job>` ([[cli]], no thread), Studio ([[config-langgraph-json]]) and `jobhunt diagrams`.
- Nodes in [[tailor-nodes]]; schemas in [[tailor-state]].

## Key contents

| Name | Kind | What it does |
|---|---|---|
| `build()` | function | `StateGraph(TailorState, context_schema=AppContext, input_schema=TailorInput, output_schema=TailorOutput)` |
| `graph` | const | `build().compile(name="tailor")` |

## Nodes and edges

| From | To | Router |
|---|---|---|
| START | `load_master` | edge |
| `load_master` | `rewrite` / `compose` / END | `route_after_load`: no master → END; fallback (LLM off, no JD) → `compose`; else `rewrite` |
| `rewrite` | `check` / `compose` | `route_after_rewrite`: stopped (budget, unreadable) → `compose` |
| `check` | `rewrite` / `compose` | `route_after_check`: no problems or stopped → `compose`; problems and `round < max_rounds` → `rewrite` (the cycle); else `compose` |
| `compose` | `render` | edge |
| `render` | END | edge |

No retry, timeout or cache policies.

```mermaid
flowchart LR
    S((START)) --> load_master
    load_master -- "LLM on" --> rewrite
    load_master -. "LLM off / no JD" .-> compose
    load_master -. "no master" .-> E((END))
    rewrite -- draft --> check
    rewrite -. "budget / unreadable" .-> compose
    check -- "problems, rounds left" --> rewrite
    check -- "passes / no rounds left" --> compose
    compose --> render --> E
```

Generated drawing: `docs/graphs/tailor.md`; also drawn inside `docs/graphs/application_xray.md`.

## Design decisions

[[ADR-024-tailor-evaluator-optimizer]] · [[ADR-026-subgraph-called-from-node]] · [[ADR-025-pdf-and-artifacts]]

## Concepts used

[[Evaluator-optimizer]] · [[Subgraphs]] · [[State mapping]] · [[Conditional edges]] · [[Input and output schemas]] · [[Runtime context]]

## Libraries

[[lib-langgraph]]

## Tests

[[Test suite#test_tailor_graph.py]]

## Gotchas

- `# LEARN:` the cycle is an ordinary conditional edge pointing backwards; the round counter in state ends it (`recursion_limit` is only the last line of defence).
- LangGraph detects a compiled graph used inside a node function, so xray and Studio draw the tailor loop inside the application although it is not a node.

## Related

[[pkg-tailor]] · [[tailor-nodes]] · [[tailor-state]] · [[apply-nodes]] · [[Tailor (subgraph)]] · [[Ch11-workflow-patterns]] · [[Ch10-subgraphs]]
