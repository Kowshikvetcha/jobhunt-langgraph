---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/discover/nodes.py, src/jobhunt/triage/nodes.py, src/jobhunt/answers/nodes.py, src/jobhunt/tracker/nodes.py
milestone: M1
aliases: [Send, map-reduce, fan-out, orchestrator-worker]
---
# Send fan-out

> **In one sentence:** a routing function that returns `[Send("node", payload), ...]` starts one task of that node per payload, all in the same super-step, each receiving its payload instead of the state — LangGraph's map step.

## Why it matters here
The number of items is only known at run time (boards, jobs, questions, mail batches). `Send` gives each item its own task with its own retry, timeout, error handler and trace, and a reducer plus the next node is the reduce.

## How jobhunt uses it
- `dispatch` in [[discover-nodes]]: one `FetchTask` per board/feed to `fetch_source`, and the Naukri site to `scan_site` — **one fan-out, two different nodes**, each with its own policies.
- [[triage-nodes]]: `route_jd` → `fetch_jd`, `route_fit` → `assess_fit`, `route_judge` → `judge` (three fan-outs in one graph).
- `route_questions` in [[answers-nodes]]: one `ResolveTask` per form question to `resolve`.
- `route_classify` in [[tracker-nodes]]: one `ClassifyTask` per **batch** of mail, not per mail ([[Batched classification]]).

## The shape
```python
def dispatch(state: DiscoverState) -> list[Send] | Literal["finish"]:
    todo = state["sources"] if state.get("round", 0) == 0 else state["candidates"]
    if not todo:
        return "finish"
    return [Send("scan_site" if s["kind"] == "site" else "fetch_source",
                 FetchTask(source=s, run_id=state["run_id"], round=state["round"]))
            for s in todo]
```

## Gotchas
- The receiving key needs a reducer, or parallel writes raise `InvalidUpdateError` ([[State and reducers]]).
- Tasks call fakes in no fixed order: `RoutedFakeChatModel` answers by content, not by queue ([[Test fakes and fixtures]]).
- Cache key functions and error handlers also get the `Send` payload ([[CachePolicy]], [[Error handlers]]).

## Learn more
[[Ch03-parallelism]] · [[Ch05-llm-nodes]] · [[Ch15-classification-streaming]] · [[ADR-012-fan-out-failures]]

## Related
[[Super-step]] · [[max_concurrency]] · [[Conditional edges]] · [[Batched interrupt]] · [[Discover (graph)]] · [[Triage (graph)]]
