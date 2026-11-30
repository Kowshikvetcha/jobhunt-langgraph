# ADR-026: The tailor subgraph is called from a node, with explicit state mapping

- **Status:** accepted
- **Date:** 2026-11-30
- **Milestone:** M5

## Context
Tailoring is a workflow with its own working state (masked master view,
drafts, findings, a round counter) that the application thread never needs.
It runs in parallel with the answers subgraph inside every application
thread, must be testable and runnable alone (`jobhunt tailor`, Studio), and
calls paid models, so it must not run twice when the thread resumes.

## Options considered
1. **Add the compiled graph as a node** (as the answers subgraph, ADR-023), sharing keys through input/output schemas.
2. **Call the compiled graph from inside a node** and map state in and out.
3. **Plain functions in one node**, no subgraph. Loses the loop as a graph: no per-step checkpoints, no Studio view, nothing to teach.

## Decision
Option 2: `apply/nodes.tailor` calls `tailor_graph.ainvoke({"job_id", "job"})`
and returns `{"tailored": ..., "events": [...]}`.
- The tailor graph has its own `TailorInput` / `TailorOutput` / `TailorState`; the node translates both ways and adds a parent-only `events` line.
- It is compiled once without a checkpointer; called inside a checkpointed node it inherits the parent's checkpointer (namespace `tailor:<task id>`), context and callbacks.
- Verified first by `scripts/spikes/subgraph_in_node.py`: context propagates, checkpoints land in the parent's thread, and the finished call is not re-run when a parallel branch's pause is resumed.
- `GRAPH_VERSION` bumped to `application-v3`.

## Consequences
- Both subgraph styles appear in the project, each where it fits: answers (shared keys, pauses inside) as a node; tailor (own schema, never pauses) called from a node.
- The same compiled graph serves the application, the `jobhunt tailor` command (no checkpointer) and Studio.
- LangGraph still detects the called graph: `get_graph(xray=1)` and Studio draw it inside the application.
- If the tailor ever needs to pause (e.g. to ask you about a bullet), an interrupt inside a called subgraph also works, but resuming re-runs the calling node up to the call: the mapping code must stay free of side effects.

## Links
- https://docs.langchain.com/oss/python/langgraph/use-subgraphs
- `src/jobhunt/apply/nodes.py` (`tailor`), `src/jobhunt/tailor/graph.py`
- `scripts/spikes/subgraph_in_node.py`, `tests/test_tailor_graph.py::test_in_an_application_a_resume_does_not_rerun_tailoring`
