---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/composition]
source: src/jobhunt/apply/nodes.py, src/jobhunt/tailor/graph.py
milestone: M5
aliases: [subgraph called from a node, explicit mapping]
---
# State mapping

> **In one sentence:** when a subgraph shares no state keys with its parent, call it from inside a node and translate parent state to its input, and its output back, by hand.

## Why it matters here
The tailor's state is drafts, findings and a round counter — nothing the application needs. Calling it from a node keeps the two schemas independent and lets the node add its own writes ([[ADR-026-subgraph-called-from-node]]).

## How jobhunt uses it
- `tailor` in [[apply-nodes]] calls `tailor_graph.ainvoke({"job_id", "job"})` and returns `{"tailored": ..., "events": [...]}`.
- Carried over without being passed: the run's **context** (services, budget), the **checkpointer** (namespace `tailor:<task id>` in the parent's thread) and tracing callbacks — confirmed by the `subgraph_in_node.py` spike ([[Spikes]]).
- Compare the answers subgraph, **added** as a node and exchanging keys by schema ([[Subgraphs]]).

## The shape
```python
async def tailor(state: ApplicationState) -> dict:
    out = await tailor_graph.ainvoke({"job_id": state["job_id"], "job": state["job"]})
    t = out["tailored"]
    return {"tailored": t, "events": [f"{utc_now()} tailor: {t['status']} ..."]}
```

## Gotchas
- When the parallel answers branch pauses and the thread resumes days later, the finished tailor call is **not** run again (`test_in_an_application_a_resume_does_not_rerun_tailoring`).
- `get_graph(xray=1)` still draws the called tailor graph inside the application.

## Learn more
[[Ch11-workflow-patterns]] · [[Ch10-subgraphs]] · [[ADR-026-subgraph-called-from-node]]

## Related
[[Subgraphs]] · [[Input and output schemas]] · [[Tailor (subgraph)]] · [[Application (graph)]]
