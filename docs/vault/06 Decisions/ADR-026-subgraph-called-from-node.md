---
type: adr
tags: [jobhunt/adr, jobhunt/tailor, jobhunt/application]
source: docs/decisions/ADR-026-subgraph-called-from-node.md
milestone: M5
aliases: [ADR-026, "ADR 026", Subgraph called from a node]
---

# ADR-026: The tailor subgraph is called from a node, with explicit state mapping

> **`apply/nodes.tailor` calls `tailor_graph.ainvoke({"job_id", "job"})` and returns `{"tailored": ..., "events": [...]}`; the tailor graph keeps its own input/output/state schemas.**

## Status
Accepted · **M5** · 2026-11-30

## Context
- Tailoring has its own working state (masked master view, drafts, findings, a round counter) the application never needs.
- It runs in parallel with the answers subgraph in every application, must be testable and runnable alone (`jobhunt tailor`, Studio), and calls paid models — so it must not run twice when the thread resumes.

## Decision
- **Option 2:** call the compiled graph from inside a node and map state in and out.
- The tailor graph has its own `TailorInput` / `TailorOutput` / `TailorState`; the node translates both ways and adds a parent-only `events` line.
- Compiled once without a checkpointer; called inside a checkpointed node it inherits the parent's checkpointer (namespace `tailor:<task id>`), context and callbacks.
- Verified first by `scripts/spikes/subgraph_in_node.py`: context propagates, checkpoints land in the parent's thread, and the finished call is not re-run when a parallel branch's pause is resumed.
- `GRAPH_VERSION` bumped to `application-v3`.

## Alternatives considered
| Option | Verdict |
|---|---|
| Add the compiled graph as a node (as answers, ADR-023) | needs shared key names |
| **Call it from a node, map state** (chosen) | own schema; parent can add its own writes |
| Plain functions in one node | loses the loop as a graph: no per-step checkpoints, no Studio view |

## Consequences / trade-offs
- Both subgraph styles exist, each where it fits: answers (shared keys, pauses inside) as a node; tailor (own schema, never pauses) called from a node.
- One compiled graph serves the application, `jobhunt tailor` (no checkpointer) and Studio.
- LangGraph still detects the called graph: `get_graph(xray=1)` and Studio draw it inside the application.
- If tailor ever pauses, resuming re-runs the calling node up to the call: the mapping code must stay side-effect free.

## Where in the code
- [[apply-nodes]] — `tailor`: the call and the mapping
- [[tailor-graph]] · [[tailor-state]]
- [[apply-graph]] — `GRAPH_VERSION`
- [[Test suite#test_tailor_graph.py]] — `test_in_an_application_a_resume_does_not_rerun_tailoring`

## Concepts
- [[Subgraphs]] · [[State mapping]] · [[Input and output schemas]]
- [[Checkpointer]] — inherited namespace

## Related ADRs
- [[ADR-023-answers-subgraph]] — the "subgraph as a node" style
- [[ADR-024-tailor-evaluator-optimizer]] — what the subgraph does
- [[ADR-018-thread-per-attempt]] — the thread it saves into

## Related
- [[Decisions MOC]]
- [[Ch11-workflow-patterns]]
- [[Ch10-subgraphs]]
- [[Tailor (subgraph)]]
- [[Spikes]]
