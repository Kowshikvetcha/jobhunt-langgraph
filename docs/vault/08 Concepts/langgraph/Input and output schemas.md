---
type: concept
tags: [jobhunt/concept, jobhunt/langgraph]
source: src/jobhunt/discover/state.py, src/jobhunt/answers/state.py, src/jobhunt/tailor/state.py
milestone: M1
aliases: [input_schema, output_schema, private state, DiscoverInput, AnswersOutput]
---
# Input and output schemas

> **In one sentence:** `StateGraph(State, input_schema=In, output_schema=Out)` limits what callers may pass in and what `invoke()` returns, while the full state stays internal to the graph.

## Why it matters here
It gives each graph a small public contract (also Studio's input form) and, for subgraphs, decides exactly which keys cross into the parent's thread.

## How jobhunt uses it
- [[discover-state]]: `DiscoverInput` (`only`, `include_feeds`, `discovery`) → `DiscoverOutput` (`run_id`, `summary`).
- [[triage-state]] and [[tracker-state]]: `TriageInput`/`TriageOutput`, `TrackerInput`/`TrackerOutput` — callers get a summary, not the fan-out bookkeeping.
- [[answers-state]]: `AnswersInput` reads the parent's job keys; `AnswersOutput` writes back only `answers`. Working keys (`questions`, `resolved`, `given`, `abandoned`) never reach the application state ([[Subgraphs]]).
- [[tailor-state]]: `TailorInput` (`job_id`, `job`) → `TailorOutput` (`tailored`); the application's `tailor` node maps them by hand ([[State mapping]]).
- [[apply-graph]] sets only `input_schema=ApplicationInput` (`job_id`, `mode`, `application_id`).

## The shape
```python
builder = StateGraph(
    AnswersState,
    context_schema=AppContext,
    input_schema=AnswersInput,     # what the parent passes in
    output_schema=AnswersOutput,   # {"answers": {...}} back to the parent
)
```

## Gotchas
- A subgraph added as a node exchanges keys **by name**: the tailor graph's schemas happen to match the application's key names, which is why chapter 11's experiment of adding it directly runs at all.
- Keep the output small: it is what lands in the caller's state (and checkpoints).

## Learn more
[[Ch03-parallelism]] · [[Ch10-subgraphs]] · [[Ch11-workflow-patterns]]

## Related
[[StateGraph]] · [[Subgraphs]] · [[State mapping]] · [[State and reducers]] · [[Agent Server and Studio]]
