---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph, jobhunt/composition]
source: src/jobhunt/apply/graph.py, src/jobhunt/apply/nodes.py, src/jobhunt/answers/graph.py, src/jobhunt/tailor/graph.py
milestone: M4
aliases: [subgraph, xray, nested graph, graph as a node]
---
# Subgraphs

> **In one sentence:** a compiled graph can be **added as a node** of another graph (keys exchanged by its input/output schemas) or **called from inside a node** (state mapped by hand); either way it runs on the parent's checkpointer, store and context.

## Why it matters here
Answering and tailoring are workflows of their own — tested alone, opened alone in Studio — yet they must live inside one application thread and pause with it.

## How jobhunt uses it
- **Added as a node:** `builder.add_node("answers", build_answers().compile())` and again as `answers_again` in [[apply-graph]] ([[Answers (subgraph)]]).
- **Called from a node:** `apply.nodes.tailor` runs `tailor_graph.ainvoke(...)` and maps state in and out ([[State mapping]], [[Tailor (subgraph)]], [[ADR-026-subgraph-called-from-node]]).
- The [[Form agent]] is a third compiled graph run inside `read_form`.
- `jobhunt diagrams` draws `get_graph(xray=1)` into `application_xray.md` ([[cli]]).

## The shape
```python
builder.add_node("answers", build_answers().compile())   # no checkpointer of its own

async def tailor(state: ApplicationState) -> dict:          # called from a node
    out = await tailor_graph.ainvoke({"job_id": state["job_id"], "job": state["job"]})
    return {"tailored": out["tailored"], "events": [...]}
```

## Gotchas
- Compile subgraphs **without** a checkpointer: inside a checkpointed parent they are saved in its thread under their own namespace (`answers:<task id>`).
- An interrupt inside pauses the parent; `aget_state(cfg, subgraphs=True)` shows the inner state.
- xray ids like `answers\3asave` break some Mermaid renderers; the CLI rewrites them to `answers__save`.
- xray also finds a subgraph that is only **called** from a node.

## Learn more
[[Ch10-subgraphs]] · [[Ch11-workflow-patterns]] · [[ADR-023-answers-subgraph]] · [[Spikes]]

## Related
[[Input and output schemas]] · [[State mapping]] · [[Joins]] · [[Interrupts]] · [[Application (graph)]]
