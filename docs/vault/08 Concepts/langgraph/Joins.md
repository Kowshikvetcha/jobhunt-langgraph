---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/apply/graph.py
milestone: M3
aliases: [join, add_edge list, fan-in, answers_again]
---
# Joins

> **In one sentence:** `add_edge(["a", "b"], "c")` makes `c` run once both `a` and `b` have finished — each source counted once, whenever it finishes.

## Why it matters here
Each application tailors the résumé and answers the form's questions in parallel; the form can only be filled once both are done, even if the answers wait days for you.

## How jobhunt uses it
- [[apply-graph]]: `builder.add_edge(["tailor", "answers"], "fill_form")`. `answers` starts a step later than `tailor` (after `read_form`); the join does not care.
- `answers_again`: a **second node holding the same compiled answers subgraph**, with a plain edge to `fill_form`, used when Naukri asks a new question after Apply (M7).
- Fan-ins after `Send` need no explicit join: the [[Super-step]] boundary is the barrier.

## The shape
```python
builder.add_edge("read_form", "answers")
builder.add_edge(["tailor", "answers"], "fill_form")      # waits for both
builder.add_node("answers_again", build_answers().compile())
builder.add_edge("answers_again", "fill_form")             # no join: no wait
```

## Gotchas
- A join fires when **every** source has finished **since it last fired**. Routing back into `answers` would wait forever for a `tailor` that never runs again — hence `answers_again` (chapter 08 §8).
- Each run of either answers node gets its own checkpoint namespace, so the second run starts clean.

## Learn more
[[Ch08-interrupts]] · [[Ch10-subgraphs]] · [[ADR-036-naukri-apply-after-approval]] · [[Test suite#test_naukri_flow.py]]

## Related
[[Nodes and edges]] · [[Subgraphs]] · [[Super-step]] · [[Application (graph)]] · [[Answers (subgraph)]]
