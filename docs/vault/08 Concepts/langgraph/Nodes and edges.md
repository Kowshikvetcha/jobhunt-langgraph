---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/playground/jd_summary.py, src/jobhunt/apply/graph.py
milestone: M0
aliases: [node, edge, add_node, add_edge, START, END]
---
# Nodes and edges

> **In one sentence:** a node is a function `state -> partial update` (sync or async, optionally taking `runtime`), and an edge says which node runs after it, from `START` to `END`.

## Why it matters here
Where a step sits decides how often it runs. Nodes can run again (retries, resumes, a re-run after an interrupt), so jobhunt keeps side effects in their own small nodes and pure logic in others.

## How jobhunt uses it
- Sync, pure nodes: `clean` in [[playground-jd-summary]], `prepare` and `approve` in [[apply-nodes]].
- Async I/O nodes (ADR-005): `summarize`, `fetch_source`, `assess_fit`, `fill_form`, `submit` — they take `runtime: Runtime[AppContext]` to reach services ([[Runtime context]]).
- Side effects isolated: `record` writes the applications row, `fill_form` drives the browser, `render` writes files, `save` writes the answer bank — each safe to repeat.
- Nodes started by [[Send fan-out]] receive the payload (`FetchTask`, `FitTask`, `ResolveTask`, `ClassifyTask`), not the state.
- A plain `add_edge(a, b)` always follows; a list of sources makes a [[Joins|join]].

## The shape
```python
def clean(state):                                        # sync, no LLM
    return {"jd_text": text, "attempts": 0}

async def summarize(state, runtime: Runtime[AppContext]):  # async, uses an LLM
    return {"summary": summary.model_dump(), "attempts": state["attempts"] + 1}

builder.add_edge(START, "clean")
builder.add_edge("clean", "summarize")
```

## Gotchas
- `langgraph dev` reports blocking calls on the event loop; nodes move file/SQLite I/O to `asyncio.to_thread` and build models with `await models.achat(role)`.
- Anything a node did before it failed happens again on retry: writes must be idempotent ([[RetryPolicy]]).

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch12-browser-nodes]] · [[ADR-005-async-first]]

## Related
[[StateGraph]] · [[Conditional edges]] · [[Super-step]] · [[Errors as data]] · [[Interrupts]] · [[lib-langgraph]]
