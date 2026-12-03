---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/discover/graph.py, src/jobhunt/apply/graph.py, src/jobhunt/playground/jd_summary.py
milestone: M0
aliases: [graph builder, compile, build()]
---
# StateGraph

> **In one sentence:** `StateGraph(State, ...)` is LangGraph's builder (a state schema plus nodes and edges); `compile()` validates the wiring and returns a runnable you `ainvoke` or `astream`.

## Why it matters here
Every pipeline stage is a graph so it can be tested, drawn, paused, resumed and traced. Writing the shape down explicitly is what lets one person audit an LLM pipeline that sends job applications ([[ADR-001-graph-api]]).

## How jobhunt uses it
- Every package has a `build()` that returns the **uncompiled** builder: [[discover-graph]], [[triage-graph]], [[apply-graph]], [[answers-graph]], [[tailor-graph]], [[tracker-graph]], [[playground-jd-summary]].
- Each module also exports `graph = build().compile(name=...)` for Studio ([[config-langgraph-json]]) and `jobhunt diagrams` (`get_graph().draw_mermaid()` in [[cli]]).
- Real runs compile with extras: triage with `cache=SqliteCache(...)` (`cli.triage`, `runner.step_triage`); the application graph with `checkpointer=` and `store=` in `apply.driver.open_graph` ([[apply-driver]]).
- Tests compile the same builder with fast retry policies and short timeouts.

## The shape
```python
builder = StateGraph(DiscoverState, context_schema=AppContext,
                     input_schema=DiscoverInput, output_schema=DiscoverOutput)
builder.add_node("plan_sources", plan_sources)
builder.add_node("fetch_source", fetch_source, retry_policy=retry, timeout=timeout,
                 error_handler=fetch_failed)
builder.add_edge(START, "plan_sources")
builder.add_conditional_edges("plan_sources", dispatch, ["fetch_source", "scan_site", "finish"])
graph = builder.compile(name="discover")
```

## Gotchas
- `build()` returns the builder on purpose: Studio and tests compile without persistence, real runs with it.
- `get_graph()` dry-runs parts of the graph with placeholder input (it calls cache key functions): see [[CachePolicy]].
- `draw_mermaid_png()` sends the graph to a public web service; the repo only uses offline `draw_mermaid()`.

## Learn more
[[Ch01-langgraph-mental-model]] · [[Ch02-tooling]] · [[ADR-001-graph-api]] · [[Glossary]]

## Related
[[State and reducers]] · [[Nodes and edges]] · [[Conditional edges]] · [[Runtime context]] · [[Input and output schemas]] · [[Checkpointer]] · [[lib-langgraph]] · [[Graphs MOC]]
