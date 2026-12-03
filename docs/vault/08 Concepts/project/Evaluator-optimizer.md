---
type: concept
tags: [jobhunt/concept, jobhunt/project, jobhunt/llm]
source: src/jobhunt/tailor/graph.py, src/jobhunt/tailor/nodes.py, src/jobhunt/tailor/checks.py
milestone: M5
aliases: [generator-evaluator loop, rewrite-check loop, workflow patterns]
---
# Evaluator-optimizer

> **In one sentence:** one LLM produces, an evaluator grades, the findings go back for a revision, in a bounded loop — the fifth of the LangGraph docs' workflow patterns.

## Why it matters here
A tailored résumé must never contain an invented claim. The loop lets a model write well while every claim is checked and anything still failing is reverted ([[ADR-024-tailor-evaluator-optimizer]]).

## How jobhunt uses it
- [[tailor-graph]]: `load_master → rewrite → check → (rewrite | compose) → render`.
- Five decisions around the loop: checkable output ([[Citations]]); evaluation in layers — `checks.check_draft` rules, then the judge ([[LLM-as-judge]]); specific item-level feedback plus the previous draft; a bound (`round` vs `max_rounds`, default 2, copied into state); a [[Fail closed]] end — `compose` reverts failing items to your own wording (`checks.repair`).
- The M0 toy: `summarize ⇄ judge` in [[playground-jd-summary]] (`MAX_ATTEMPTS = 2`).

## The shape
```python
def route_after_check(state):
    if state.get("stopped") or not state["problems"]:
        return "compose"
    return "rewrite" if state["round"] < state["max_rounds"] else "compose"
```

## Gotchas
- A draft that breaks a code rule never costs a judge call.
- The packet says which result you got: `tailored`, `tailored_with_reverts` or `baseline`.
- `"40".rstrip("0")` is `"4"`: the number rule once stripped zeros from every number.

## Learn more
[[Ch11-workflow-patterns]] · [[ADR-024-tailor-evaluator-optimizer]] · [[Test suite#test_tailor_graph.py]]

## Related
[[Tailor (subgraph)]] · [[Citations]] · [[Fail closed]] · [[Conditional edges]] · [[Workflow vs agent]]
