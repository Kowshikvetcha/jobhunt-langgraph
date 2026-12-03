---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/apply/nodes.py, src/jobhunt/tailor/nodes.py, src/jobhunt/triage/nodes.py
milestone: M0
aliases: [add_conditional_edges, routing function, router, loop]
---
# Conditional edges

> **In one sentence:** `add_conditional_edges(node, fn, targets)` calls `fn(state)` after the node and follows what it returns: a node name, `END`, a list of node names (parallel branches), or a list of `Send` objects.

## Why it matters here
All branching and every loop in jobhunt is a routing function that reads only state, so routing is testable without models and visible in the diagrams.

## How jobhunt uses it
- **Loops:** `after_judge` in [[playground-jd-summary]] (bounded by `MAX_ATTEMPTS`); `route_after_check` in [[tailor-nodes]] sends `check -> rewrite` until `round == max_rounds`.
- **Branching:** `route_after_load`, `route_after_review`, `route_after_prepare`, `route_after_approve` in [[apply-nodes]]; `route_after_submit` in [[apply-submit]] (to `check_sent`, `fill_form`, `answers_again` or `record`).
- **Parallel over nodes:** `route_after_load` returns `["tailor", "read_form"]` for a qualified job.
- **Parallel over data:** `dispatch` ([[discover-nodes]]), `route_jd` / `route_fit` / `route_judge` ([[triage-nodes]]), `route_questions` ([[answers-nodes]]), `route_classify` ([[tracker-nodes]]) return `Send`s or a node name.
- The third argument lists every possible target so `get_graph()` draws a complete diagram.

## The shape
```python
def route_after_check(state: TailorState) -> Literal["rewrite", "compose"]:
    if state.get("stopped") or not state["problems"]:
        return "compose"
    return "rewrite" if state["round"] < state["max_rounds"] else "compose"

builder.add_conditional_edges("check", route_after_check, ["rewrite", "compose"])
```

## Gotchas
- Bound every loop with a counter in state; `recursion_limit` (`GraphRecursionError`) is only the backstop.
- Copy limits into state at start (`max_rounds`) so a settings edit cannot stretch a run in progress.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch03-parallelism]] · [[Ch11-workflow-patterns]]

## Related
[[Nodes and edges]] · [[Send fan-out]] · [[Joins]] · [[Evaluator-optimizer]] · [[StateGraph]]
